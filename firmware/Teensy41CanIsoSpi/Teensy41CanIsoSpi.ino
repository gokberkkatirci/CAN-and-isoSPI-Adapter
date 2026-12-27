// SPDX-FileCopyrightText: 2026 gokberkkatirci
// SPDX-License-Identifier: MIT

// USB bridge for the six-CAN / six-isoSPI Teensy 4.1 carrier (CAN6_isoSPI6_T41).
//
// CAN1-CAN3 use the i.MX RT1062 FlexCAN controllers (FlexCAN_T4, bundled with
// Teensyduino). CAN4-CAN6 use MCP2518FD controllers on SPI1 (ACAN2517FD
// library). isoSPI ports 1-6 are three ADBMS6822 dual bridges on SPI.
// Every CAN port has its own switched, isolated transceiver supply that stays
// off until the port is opened.

#include <Arduino.h>
#include <ACAN2517FD.h>
#include <EEPROM.h>
#include <FlexCAN_T4.h>
#include <SPI.h>

#include "Protocol.h"
#include "Bms.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#if !defined(ARDUINO_TEENSY41)
#error Select Teensy 4.1 (teensy:avr:teensy41).
#endif

namespace {

// ---- Carrier pin map (see hardware/teensy41/README.md) ----
constexpr uint8_t CanEnablePin[6] = {17, 18, 19, 20, 21, 24};
constexpr uint8_t CanPowerFault = 25;          // TPS2553 FAULT, wired-OR, active low
constexpr uint8_t IsoCs[6] = {10, 9, 8, 7, 6, 5};
// Pins 2-4 and 14-16 stay unused inputs. On R0A-R0C they are wired to the ADBMS6822 INTR
// outputs, which can reach 5 V; R0D leaves them open.
constexpr uint8_t McpCs[3] = {38, 37, 36};     // CAN4, CAN5, CAN6
constexpr uint8_t McpInt[3] = {35, 34, 33};
constexpr uint8_t McpMiso = 39;                // SPI1 alternate MISO
constexpr uint8_t LedOk = 28;
constexpr uint8_t LedErr = 29;
constexpr uint8_t UsbCc1 = A16;                // pin 40
constexpr uint8_t UsbCc2 = A17;                // pin 41
constexpr size_t IsoLimit = 4 + adapter::ProbeBytes;  // 32 devices plus overlength probe
constexpr size_t LineCapacity = 2 * IsoLimit + 128;

FlexCAN_T4<CAN1, RX_SIZE_256, TX_SIZE_16> flex1;
FlexCAN_T4<CAN2, RX_SIZE_256, TX_SIZE_16> flex2;
FlexCAN_T4<CAN3, RX_SIZE_256, TX_SIZE_16> flex3;
ACAN2517FD mcp4(McpCs[0], SPI1, McpInt[0]);
ACAN2517FD mcp5(McpCs[1], SPI1, McpInt[1]);
ACAN2517FD mcp6(McpCs[2], SPI1, McpInt[2]);
ACAN2517FD *const mcp[3] = {&mcp4, &mcp5, &mcp6};

uint32_t canRate[6] = {0, 0, 0, 0, 0, 0};       // kbit/s, 0 when closed
uint32_t canError[6] = {0, 0, 0, 0, 0, 0};  // last raw ESR1 / MCP TREC
bool busOff[6] = {};
bool starting[6] = {};
bool budgetFault = false;
uint32_t txQueued[6] = {}, rxReceived[6] = {}, rxDropped[6] = {};
uint32_t rxOverrun[6] = {}, rxUnsupported[6] = {};
struct Frame {
  uint32_t id = 0;
  bool extended = false;
  uint8_t len = 0;
  uint8_t data[8] = {};
};
adapter::Queue<Frame, 128> rxQueue[6];
constexpr uint32_t ReplyTimeoutMs = 1000;
char response[LineCapacity];
size_t responseSize = 0, responseOffset = 0;
uint32_t responseStarted = 0;
adapter::BmsFamily bmsFamily[6] = {};
size_t bmsCount[6] = {};
bool bmsValid[6] = {};
bool usbStalled = false;
bool powerFault = false;

char request[LineCapacity];
size_t requestSize = 0;
bool discardLine = false;
bool sessionOpen = false;

// Commands are processed only when the previous reply has left this buffer.
// Never wait for the host in reply(): supply-fault servicing must keep running.
void reply(const char *format, ...) {
  va_list args;
  va_start(args, format);
  const int length = vsnprintf(response, sizeof(response), format, args);
  va_end(args);
  if (length < 0 || static_cast<size_t>(length) >= sizeof(response)) {
    strcpy(response, "ERR reply-size\n");
    responseSize = strlen(response);
  } else {
    responseSize = static_cast<size_t>(length);
  }
  responseOffset = 0;
  responseStarted = millis();
}

using adapter::digit;
using adapter::number;

bool fromHex(const char *text, uint8_t *bytes, size_t capacity, size_t &size) {
  const size_t length = strlen(text);
  if (length % 2 || length / 2 > capacity) return false;
  size = length / 2;
  for (size_t i = 0; i < size; ++i) {
    const int high = digit(text[2 * i]);
    const int low = digit(text[2 * i + 1]);
    if (high < 0 || low < 0) return false;
    bytes[i] = static_cast<uint8_t>(high * 16 + low);
  }
  return true;
}

void toHex(const uint8_t *bytes, size_t size, char *hex) {
  constexpr char alphabet[] = "0123456789ABCDEF";
  for (size_t i = 0; i < size; ++i) {
    hex[2 * i] = alphabet[bytes[i] >> 4];
    hex[2 * i + 1] = alphabet[bytes[i] & 0x0F];
  }
  hex[2 * size] = '\0';
}

// ---- USB-C power budget ----
// The carrier presents 5.1 kOhm Rd on CC1/CC2. The source's Rp sets the
// voltage on the connected CC pin (USB Type-C spec, vRd ranges).
enum class UsbPower { Unknown, Default, Medium, High };

UsbPower usbPower(float &volts) {
  const int raw = max(analogRead(UsbCc1), analogRead(UsbCc2));
  volts = raw * 3.3f / 1023.0f;
  if (volts < 0.2f || volts > 2.1f) return UsbPower::Unknown;
  if (volts < 0.66f) return UsbPower::Default;
  if (volts < 1.23f) return UsbPower::Medium;
  return UsbPower::High;
}

const char *usbPowerName(UsbPower p) {
  switch (p) {
    case UsbPower::Default: return "DEFAULT";
    case UsbPower::Medium: return "1.5A";
    case UsbPower::High: return "3.0A";
    default: return "UNKNOWN";
  }
}

// Provisional worst case: ~110 mA per open CAN port while transmitting dominant.
// A default USB 2.0 port (500 mA) is limited to two open CAN ports.
size_t openCount() {
  size_t n = 0;
  for (uint32_t r : canRate) n += r != 0;
  return n;
}

// ---- CAN ----
void setLeds() {
  bool error = powerFault || usbStalled || budgetFault;
  for (bool off : busOff) error = error || off;
  digitalWrite(LedErr, error ? HIGH : LOW);
  digitalWrite(LedOk, openCount() ? HIGH : LOW);
}

void powerOff(size_t ch) {
  digitalWrite(CanEnablePin[ch], LOW);
}

void stopCan(size_t ch) {
  // Disconnect the transceiver before any SPI operation or driver shutdown.
  powerOff(ch);
  if (canRate[ch]) {
    if (ch >= 3) {
      mcp[ch - 3]->end();
    } else {
      // Restore the controller completely on the next open. While closed,
      // detach TX from the peripheral and hold it recessive (carrier pull-up).
      const uint8_t txPin[3] = {22, 1, 31};
      pinMode(txPin[ch], INPUT);
    }
  }
  canRate[ch] = 0;
  starting[ch] = false;
  rxQueue[ch].clear();
  setLeds();
}

void stopAllCan() {
  for (size_t ch = 0; ch < 6; ++ch) stopCan(ch);
}

bool flexBegin(size_t ch, uint32_t bitrate) {
  switch (ch) {
    case 0: flex1.begin(); flex1.setBaudRate(bitrate); flex1.enableFIFO(); return true;
    case 1: flex2.begin(); flex2.setBaudRate(bitrate); flex2.enableFIFO(); return true;
    case 2: flex3.begin(); flex3.setBaudRate(bitrate); flex3.enableFIFO(); return true;
    default: return false;
  }
}

uint32_t mcpBegin(size_t ch, uint32_t bitrate) {
  ACAN2517FDSettings settings(ACAN2517FDSettings::OSC_40MHz, bitrate, DataBitRateFactor::x1);
  settings.mRequestedMode = ACAN2517FDSettings::Normal20B;   // Classical CAN
  settings.mDriverReceiveFIFOSize = 64;
  ACAN2517FD *c = mcp[ch - 3];
  switch (ch) {
    case 3: return c->begin(settings, [] { mcp4.isr(); });
    case 4: return c->begin(settings, [] { mcp5.isr(); });
    default: return c->begin(settings, [] { mcp6.isr(); });
  }
}

void serviceCanFaults() {
  if (digitalRead(CanPowerFault) == LOW && openCount()) {
    // First switch every supply off; driver shutdown may involve SPI.
    for (uint8_t pin : CanEnablePin) digitalWrite(pin, LOW);
    powerFault = true;
    stopAllCan();
    return;
  }
  const uint32_t buses[3] = {CAN1, CAN2, CAN3};
  for (size_t ch = 0; ch < 6; ++ch) {
    if (!canRate[ch] || starting[ch]) continue;
    const uint32_t raw = ch < 3 ? FLEXCANb_ESR1(buses[ch]) : mcp[ch - 3]->errorCounters();
    canError[ch] = raw;
    // FlexCAN ESR1 FLT_CONF[1], MCP2518FD CiTREC.TXBO (DS20006027B).
    if ((ch < 3 && (raw & 0x20U)) || (ch >= 3 && (raw & (1UL << 21)))) {
      busOff[ch] = true;
      stopCan(ch);  // explicit CAN OPEN required; never auto-restart transmission
    }
  }
  if (openCount() > 2) {
    float volts = 0;
    const UsbPower p = usbPower(volts);
    if (p != UsbPower::Medium && p != UsbPower::High) {
      budgetFault = true;
      stopAllCan();
    }
  }
}

// Do not enter the library's software TX queue: it has no public flush API.
// Only this main loop submits frames; an ISR can free, but cannot occupy, a
// mailbox between this check and write(). A full controller is reported busy.
bool flexTryWrite(size_t ch, const CAN_message_t &frame) {
  const uint32_t buses[3] = {CAN1, CAN2, CAN3};
  for (uint8_t i = 0; i < FLEXCANb_MAXMB_SIZE(buses[ch]); ++i) {
    if (FLEXCAN_get_code(FLEXCANb_MBn_CS(buses[ch], i)) == FLEXCAN_MB_CODE_TX_INACTIVE) {
      switch (ch) {
        case 0: return flex1.write(frame) > 0;
        case 1: return flex2.write(frame) > 0;
        default: return flex3.write(frame) > 0;
      }
    }
  }
  return false;
}

bool channel(const char *text, size_t &ch) {
  uint32_t v = 0;
  if (!number(text, 10, 6, v) || v < 1) return false;
  ch = v - 1;
  return true;
}

void openCan(const char *chText, const char *rateText) {
  size_t ch = 0;
  uint32_t kbps = 0;
  if (!channel(chText, ch)) {
    reply("ERR can-channel\n");
    return;
  }
  if (!number(rateText, 10, 1000, kbps) ||
      (kbps != 125 && kbps != 250 && kbps != 500 && kbps != 1000)) {
    reply("ERR can-rate\n");
    return;
  }
  if (canRate[ch]) {
    reply("ERR can-already-open\n");
    return;
  }
  float volts = 0;
  const UsbPower p = usbPower(volts);
  if ((p == UsbPower::Default || p == UsbPower::Unknown) && openCount() >= 2) {
    reply("ERR usb-power-budget %s\n", usbPowerName(p));
    return;
  }
  if (usbStalled) {
    reply("ERR usb-stalled-reconnect\n");
    return;
  }
  canError[ch] = 0;
  busOff[ch] = false;
  rxQueue[ch].clear();
  txQueued[ch] = rxReceived[ch] = rxDropped[ch] = 0;
  rxOverrun[ch] = rxUnsupported[ch] = 0;
  const uint32_t bitrate = kbps * 1000;
  if (ch < 3) {
    flexBegin(ch, bitrate);
  } else {
    const uint32_t code = mcpBegin(ch, bitrate);
    if (code) {
      mcp[ch - 3]->end();
      reply("ERR can-init 0x%lX\n", static_cast<unsigned long>(code));
      return;
    }
  }
  // Initialize the CAN TX pin recessive before enabling the isolated supply.
  canRate[ch] = kbps;
  starting[ch] = true;
  powerFault = false;
  budgetFault = false;
  digitalWrite(CanEnablePin[ch], HIGH);
  for (unsigned i = 0; i < 25; ++i) {
    delay(1);
    serviceCanFaults();
    if (!canRate[ch] || !Serial) {
      stopAllCan();
      reply("ERR can-startup\n");
      return;
    }
  }
  starting[ch] = false;
  setLeds();
  reply("OK CAN%u %lu ACTIVE\n", static_cast<unsigned>(ch + 1), static_cast<unsigned long>(kbps));
}

void sendCan(const char *chText, const char *format, const char *identifier, const char *payload) {
  size_t ch = 0;
  const bool extended = strcmp(format, "X") == 0;
  uint32_t id = 0;
  uint8_t data[8];
  size_t length = 0;
  if (!channel(chText, ch) || (!extended && strcmp(format, "S") != 0) ||
      !number(identifier, 16, extended ? 0x1FFFFFFFU : 0x7FFU, id) ||
      (strcmp(payload, "-") != 0 && !fromHex(payload, data, sizeof(data), length))) {
    reply("ERR can-frame\n");
    return;
  }
  if (!canRate[ch]) {
    reply("ERR can-closed\n");
    return;
  }
  bool ok = false;
  if (ch < 3) {
    CAN_message_t m;
    m.id = id;
    m.flags.extended = extended;
    m.len = static_cast<uint8_t>(length);
    memcpy(m.buf, data, length);
    ok = flexTryWrite(ch, m);
  } else {
    CANFDMessage m;
    m.id = id;
    m.ext = extended;
    m.type = CANFDMessage::CAN_DATA;
    m.len = static_cast<uint8_t>(length);
    memcpy(m.data, data, length);
    ok = mcp[ch - 3]->tryToSend(m);
  }
  if (ok) { ++txQueued[ch]; reply("OK QUEUED\n"); }
  else reply("ERR can-write\n");
}

// Drain controller/driver FIFOs every loop, independently of host polling.
// The bounded application queues drop newest frames when full and count it.
void serviceCanReceive() {
  for (size_t ch = 0; ch < 6; ++ch) {
    if (!canRate[ch]) continue;
    for (unsigned n = 0; n < 16; ++n) {
      Frame frame;
      if (ch < 3) {
        CAN_message_t m;
        int got = ch == 0 ? flex1.read(m) : ch == 1 ? flex2.read(m) : flex3.read(m);
        if (!got) break;
        if (m.flags.overrun) ++rxOverrun[ch];
        if (m.flags.remote || m.len > 8) { ++rxUnsupported[ch]; continue; }
        frame.id = m.id;
        frame.extended = m.flags.extended;
        frame.len = m.len;
        memcpy(frame.data, m.buf, m.len);
      } else {
        CANFDMessage m;
        if (!mcp[ch - 3]->receive(m)) break;
        if (m.type != CANFDMessage::CAN_DATA || m.len > 8) {
          ++rxUnsupported[ch];
          continue;
        }
        frame.id = m.id;
        frame.extended = m.ext;
        frame.len = m.len;
        memcpy(frame.data, m.data, m.len);
      }
      ++rxReceived[ch];
      if (!rxQueue[ch].push(frame)) ++rxDropped[ch];
    }
  }
}

void receiveCan(const char *chText) {
  size_t ch = 0;
  if (!channel(chText, ch)) { reply("ERR can-channel\n"); return; }
  if (!canRate[ch]) { reply("ERR can-closed\n"); return; }
  Frame frame;
  if (!rxQueue[ch].pop(frame)) { reply("OK EMPTY\n"); return; }
  char hex[17];
  toHex(frame.data, frame.len, hex);
  reply("OK RX %u %c %lX %s\n", static_cast<unsigned>(ch + 1), frame.extended ? 'X' : 'S',
        static_cast<unsigned long>(frame.id), frame.len ? hex : "-");
}

void canStats(const char *chText) {
  size_t ch = 0;
  if (!channel(chText, ch)) { reply("ERR can-channel\n"); return; }
  const unsigned hwOverflow = ch >= 3 && canRate[ch]
      ? mcp[ch - 3]->hardwareReceiveBufferOverflowCount() : 0;
  reply("OK STATS %u TXQ=%lu RX=%lu DROP=%lu QUEUE=%u OVERRUN=%lu HWOVF=%u UNSUP=%lu BUSOFF=%u RAW=0x%lX\n",
        static_cast<unsigned>(ch + 1), static_cast<unsigned long>(txQueued[ch]),
        static_cast<unsigned long>(rxReceived[ch]), static_cast<unsigned long>(rxDropped[ch]),
        static_cast<unsigned>(rxQueue[ch].size()), static_cast<unsigned long>(rxOverrun[ch]),
        hwOverflow, static_cast<unsigned long>(rxUnsupported[ch]), busOff[ch] ? 1U : 0U,
        static_cast<unsigned long>(canError[ch]));
}

// ---- isoSPI ----
void isoTransfer(const char *portText, const char *rateText, const char *wakeText, const char *payload) {
  size_t port = 0;
  uint32_t rate = 0;
  uint32_t wakes = 0;
  uint8_t bytes[IsoLimit];
  size_t length = 0;
  if (!channel(portText, port) || !number(rateText, 10, 2000000, rate) ||
      (rate != 100000 && rate != 500000 && rate != 1000000 && rate != 2000000) ||
      !number(wakeText, 10, 32, wakes) || !fromHex(payload, bytes, sizeof(bytes), length) || !length) {
    reply("ERR iso-arguments\n");
    return;
  }
  bmsValid[port] = false;
  const uint8_t cs = IsoCs[port];
  SPI.beginTransaction(SPISettings(rate, MSBFIRST, SPI_MODE0));
  for (uint32_t i = 0; i < wakes; ++i) {
    // A short CS low pulse makes the bridge send an isoSPI wake-up pulse.
    digitalWriteFast(cs, LOW);
    delayMicroseconds(30);
    digitalWriteFast(cs, HIGH);
    delayMicroseconds(1000);
    serviceCanFaults();
    if (!Serial) {
      digitalWriteFast(cs, HIGH);
      SPI.endTransaction();
      stopAllCan();
      return;
    }
  }
  digitalWriteFast(cs, LOW);
  delayMicroseconds(30);
  for (size_t i = 0; i < length; ++i) bytes[i] = SPI.transfer(bytes[i]);
  delayMicroseconds(2);
  digitalWriteFast(cs, HIGH);
  SPI.endTransaction();
  char hex[2 * IsoLimit + 1];
  toHex(bytes, length, hex);
  reply("OK ISO %u %s\n", static_cast<unsigned>(port + 1), hex);
}

// Read-only enumeration. Wake and data transfers remain at 1 MHz until
// the physical chain/cable is qualified. No configuration/balancing writes.
bool bmsReadWire(size_t port, uint16_t command, uint8_t *data, size_t size, bool wake) {
  const uint8_t cs = IsoCs[port];
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  if (wake) {
    // Wake propagation depends on chain topology: one pulse per possible IC.
    for (size_t i = 0; i <= adapter::MaxChain; ++i) {
      digitalWrite(cs, LOW); delayMicroseconds(30);
      digitalWrite(cs, HIGH); delayMicroseconds(1000);
      serviceCanFaults();
      serviceCanReceive();
      if (!Serial) { SPI.endTransaction(); stopAllCan(); return false; }
    }
  }
  const uint8_t cmd[2] = {static_cast<uint8_t>(command >> 8), static_cast<uint8_t>(command)};
  const uint16_t pec = adapter::pec15(cmd, 2);
  digitalWrite(cs, LOW); delayMicroseconds(30);
  SPI.transfer(cmd[0]); SPI.transfer(cmd[1]);
  SPI.transfer(static_cast<uint8_t>(pec >> 8)); SPI.transfer(static_cast<uint8_t>(pec));
  for (size_t i = 0; i < size; ++i) data[i] = SPI.transfer(0xFF);
  delayMicroseconds(2); digitalWrite(cs, HIGH);
  SPI.endTransaction();
  serviceCanFaults();
  serviceCanReceive();
  return static_cast<bool>(Serial);
}

const char *familyName(adapter::BmsFamily family) {
  return family == adapter::BmsFamily::Adbms1818 ? "ADBMS1818" : "ADBMS6830B";
}

int probeBms(size_t port, adapter::BmsFamily family) {
  const uint16_t command = family == adapter::BmsFamily::Adbms1818 ? 0x0002 : 0x002C;
  uint8_t data[adapter::ProbeBytes];
  int previous = -1;
  for (unsigned repeat = 0; repeat < 3; ++repeat) {
    if (!bmsReadWire(port, command, data, sizeof(data), true)) return -4;
    const int count = adapter::countBmsBlocks(family, data);
    if (count <= 0) return count;
    if (repeat && count != previous) return -5;
    previous = count;
  }
  return previous;
}

void bmsScan(const char *portText, const char *familyText) {
  size_t port = 0;
  if (!channel(portText, port)) { reply("ERR iso-port\n"); return; }
  adapter::BmsFamily family;
  // AUTO only identifies the verified 6830B SID. Never guess that a failed
  // SID read is an 1818, or try undocumented commands for restricted parts.
  if (!strcmp(familyText, "ADBMS1818")) family = adapter::BmsFamily::Adbms1818;
  else if (!strcmp(familyText, "ADBMS6830B") || !strcmp(familyText, "AUTO"))
    family = adapter::BmsFamily::Adbms6830b;
  else { reply("ERR bms-family-unsupported\n"); return; }
  bmsValid[port] = false;
  const int count = probeBms(port, family);
  if (count <= 0) { reply("ERR bms-probe %d\n", count); return; }
  if (bmsCount[port] && (bmsCount[port] != static_cast<size_t>(count) || bmsFamily[port] != family)) {
    reply("ERR bms-topology-changed OLD=%u NEW=%u RESET-REQUIRED\n",
          static_cast<unsigned>(bmsCount[port]), static_cast<unsigned>(count));
    return;
  }
  bmsFamily[port] = family;
  bmsCount[port] = count;
  bmsValid[port] = true;
  reply("OK BMS %u PROFILE=%s COUNT=%u CELLS_PER_IC=%u ID=%s\n",
        static_cast<unsigned>(port + 1), familyName(family), static_cast<unsigned>(count),
        family == adapter::BmsFamily::Adbms1818 ? 18U : 16U,
        family == adapter::BmsFamily::Adbms1818 ? "USER-SELECTED" : "SID-VERIFIED");
}

void bmsGroup(const char *portText, const char *groupText) {
  size_t port = 0;
  if (!channel(portText, port)) { reply("ERR iso-port\n"); return; }
  if (!bmsValid[port]) { reply("ERR bms-scan-required\n"); return; }
  if (strlen(groupText) != 1 || *groupText < 'A' || *groupText > 'F') {
    reply("ERR bms-group\n"); return;
  }
  // Verify the entire reachable chain before returning any register data.
  const int count = probeBms(port, bmsFamily[port]);
  if (count != static_cast<int>(bmsCount[port])) {
    bmsValid[port] = false;
    reply("ERR bms-chain-changed-or-unreadable\n"); return;
  }
  constexpr uint16_t commands[6] = {0x0004, 0x0006, 0x0008, 0x000A, 0x0009, 0x000B};
  uint8_t data[adapter::ProbeBytes];
  const size_t size = (bmsCount[port] + 1) * 8;
  if (!bmsReadWire(port, commands[*groupText - 'A'], data, size, false)) {
    bmsValid[port] = false; return;
  }
  for (size_t i = 0; i < bmsCount[port]; ++i) {
    if (!adapter::validBmsBlock(bmsFamily[port], data + i * 8)) {
      bmsValid[port] = false; reply("ERR bms-pec IC=%u\n", static_cast<unsigned>(i + 1)); return;
    }
  }
  // One sentinel block detects an added device. Do not silently truncate.
  for (size_t i = bmsCount[port] * 8; i < size; ++i) {
    if (data[i] != 0xFF) {
      bmsValid[port] = false; reply("ERR bms-chain-changed-or-unreadable\n"); return;
    }
  }
  char hex[2 * adapter::ProbeBytes + 1];
  toHex(data, bmsCount[port] * 8, hex);
  reply("OK BMSREG %u GROUP=%s COUNT=%u RAW=%s\n", static_cast<unsigned>(port + 1), groupText,
        static_cast<unsigned>(bmsCount[port]), hex);
}

void status() {
  float volts = 0;
  const UsbPower p = usbPower(volts);
  char rates[64];
  snprintf(rates, sizeof(rates), "%lu,%lu,%lu,%lu,%lu,%lu",
           static_cast<unsigned long>(canRate[0]), static_cast<unsigned long>(canRate[1]),
           static_cast<unsigned long>(canRate[2]), static_cast<unsigned long>(canRate[3]),
           static_cast<unsigned long>(canRate[4]), static_cast<unsigned long>(canRate[5]));
  reply("OK STATUS CAN=%s FAULT=%d USB=%s CC=%.2fV STALL=%u BUDGET=%u\n", rates,
        powerFault ? 1 : 0, usbPowerName(p), static_cast<double>(volts), usbStalled ? 1U : 0U,
        budgetFault ? 1U : 0U);
}

// ---- Board identity ----
// Several adapters can share one host. Each reports the Teensy's factory-programmed
// unique ID (OCOTP MAC fuses) and an optional user label kept in EEPROM.
constexpr int LabelAddress = 0;
constexpr size_t LabelSize = 24;   // magic byte + up to 22 characters + NUL

bool labelChar(char c) {
  return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') ||
         (c >= 'a' && c <= 'z') || c == '-' || c == '_';
}

void readLabel(char *label) {
  label[0] = '\0';
  if (EEPROM.read(LabelAddress) != 0xA5) return;
  for (size_t i = 0; i < LabelSize - 2; ++i) {
    const char c = static_cast<char>(EEPROM.read(LabelAddress + 1 + i));
    if (!c) { label[i] = '\0'; return; }
    if (!labelChar(c)) { label[0] = '\0'; return; }
    label[i] = c;
  }
  label[LabelSize - 2] = '\0';
}

void identity() {
  char label[LabelSize];
  readLabel(label);
  reply("OK ID %08lX%08lX LABEL=%s\n", static_cast<unsigned long>(HW_OCOTP_MAC1),
        static_cast<unsigned long>(HW_OCOTP_MAC0), label[0] ? label : "-");
}

void setLabel(const char *text) {
  const size_t length = strlen(text);
  if (!length || length > LabelSize - 2) {
    reply("ERR label-length\n");
    return;
  }
  for (size_t i = 0; i < length; ++i) {
    const char c = text[i];
    if (!labelChar(c)) {
      reply("ERR label-chars\n");
      return;
    }
  }
  EEPROM.update(LabelAddress, 0);  // invalidate until the whole label is stored
  for (size_t i = 0; i <= length; ++i) EEPROM.update(LabelAddress + 1 + i, i < length ? text[i] : 0);
  EEPROM.update(LabelAddress, 0xA5);
  identity();
}

bool matches(const char *token, const char *word) {
  return strcmp(token, word) == 0;
}

void runCommand(char *line) {
  const char *token[7];
  size_t count = 0;
  char *context = nullptr;
  for (char *t = strtok_r(line, " \t", &context); t; t = strtok_r(nullptr, " \t", &context)) {
    if (count == sizeof(token) / sizeof(token[0])) {
      reply("ERR syntax\n");
      return;
    }
    token[count++] = t;
  }
  if (!count) return;

  if (count == 1 && matches(token[0], "VERSION")) {
    reply("OK VERSION 0.2.0 PROTOCOL=1 BOARD=T41-R0D\n");
  } else if (count == 1 && matches(token[0], "PING")) {
    reply("OK CAN6-ISOSPI6 1\n");
  } else if (count == 1 && matches(token[0], "ID")) {
    identity();
  } else if (count == 3 && matches(token[0], "ID") && matches(token[1], "SET")) {
    setLabel(token[2]);
  } else if (count == 1 && matches(token[0], "MAP")) {
    reply("OK MAP CH1=FLEXCAN1,ISO1 CH2=FLEXCAN2,ISO2 CH3=FLEXCAN3,ISO3 CH4=MCP2518FD,ISO4 "
          "CH5=MCP2518FD,ISO5 CH6=MCP2518FD,ISO6\n");
  } else if (count == 1 && matches(token[0], "STATUS")) {
    status();
  } else if (count == 4 && matches(token[0], "CAN") && matches(token[1], "OPEN")) {
    openCan(token[2], token[3]);
  } else if (count == 3 && matches(token[0], "CAN") && matches(token[1], "STATS")) {
    canStats(token[2]);
  } else if (count == 3 && matches(token[0], "CAN") && matches(token[1], "CLOSE")) {
    size_t ch = 0;
    if (matches(token[2], "ALL")) {
      stopAllCan();
      reply("OK CLOSED\n");
    } else if (channel(token[2], ch)) {
      stopCan(ch);
      reply("OK CLOSED\n");
    } else {
      reply("ERR can-channel\n");
    }
  } else if (count == 3 && matches(token[0], "CAN") && matches(token[1], "RX")) {
    receiveCan(token[2]);
  } else if (count == 6 && matches(token[0], "CAN") && matches(token[1], "TX")) {
    sendCan(token[2], token[3], token[4], token[5]);
  } else if (count == 4 && matches(token[0], "BMS") && matches(token[1], "SCAN")) {
    bmsScan(token[2], token[3]);
  } else if (count == 4 && matches(token[0], "BMS") && matches(token[1], "GROUP")) {
    bmsGroup(token[2], token[3]);
  } else if (count == 3 && matches(token[0], "BMS") && matches(token[1], "RESET")) {
    size_t port = 0;
    if (!channel(token[2], port)) { reply("ERR iso-port\n"); return; }
    bmsCount[port] = 0;
    bmsValid[port] = false;
    bmsFamily[port] = adapter::BmsFamily::None;
    reply("OK BMS RESET\n");
  } else if (count == 6 && matches(token[0], "ISO") && matches(token[1], "XFER")) {
    isoTransfer(token[2], token[3], token[4], token[5]);
  } else {
    reply("ERR syntax\n");
  }
}

void serialService() {
  const bool connected = static_cast<bool>(Serial);  // DTR asserted by the host
  if (!connected) {
    if (sessionOpen) {
      stopAllCan();
      while (Serial.available()) Serial.read();
      requestSize = 0;
      discardLine = false;
      responseSize = responseOffset = 0;
      for (bool &valid : bmsValid) valid = false;
      usbStalled = false;
      setLeds();
      sessionOpen = false;
    }
    return;
  }
  sessionOpen = true;
  if (responseSize) return;
  for (unsigned i = 0; i < 64 && Serial.available(); ++i) {
    const int c = Serial.read();
    if (c < 0) return;
    if (c == '\r' || c == '\n') {
      if (discardLine) reply("ERR invalid-line\n");
      else if (requestSize) {
        request[requestSize] = '\0';
        runCommand(request);
      }
      requestSize = 0;
      discardLine = false;
      if (responseSize) return;
    } else if (!discardLine) {
      if ((c != '\t' && (c < 32 || c > 126)) || requestSize >= sizeof(request) - 1) discardLine = true;
      else request[requestSize++] = static_cast<char>(c);
    }
  }
}

void serviceUsbTransmit() {
  if (!responseSize || !Serial) return;
  const int room = Serial.availableForWrite();
  if (room > 0) {
    const size_t remaining = responseSize - responseOffset;
    const size_t count = remaining < static_cast<size_t>(room) ? remaining : room;
    responseOffset += Serial.write(
        reinterpret_cast<const uint8_t *>(response + responseOffset), count);
    if (responseOffset == responseSize) responseSize = responseOffset = 0;
  }
  if (responseSize && static_cast<uint32_t>(millis() - responseStarted) >= ReplyTimeoutMs) {
    stopAllCan();
    usbStalled = true;  // require DTR low/high before another CAN OPEN
    setLeds();
  }
}

}  // namespace

void setup() {
  for (uint8_t pin : CanEnablePin) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  pinMode(CanPowerFault, INPUT);  // 10 kOhm pull-up on the carrier
  for (uint8_t pin : IsoCs) {
    digitalWrite(pin, HIGH);
    pinMode(pin, OUTPUT);
  }
  for (uint8_t pin : McpCs) {
    digitalWrite(pin, HIGH);
    pinMode(pin, OUTPUT);
  }
  pinMode(LedOk, OUTPUT);
  pinMode(LedErr, OUTPUT);
  setLeds();
  analogReadResolution(10);
  SPI.begin();
  SPI1.setMISO(McpMiso);
  SPI1.begin();
  Serial.begin(115200);
}

void loop() {
  serviceCanFaults();
  serviceCanReceive();
  serialService();
  serviceUsbTransmit();
}
