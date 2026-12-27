// SPDX-FileCopyrightText: 2026 gokberkkatirci
// SPDX-License-Identifier: MIT

#pragma once
// Host-only behavioral doubles. The separate target build checks real APIs.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <deque>
#include <string>
using std::max;
constexpr int LOW = 0, HIGH = 1, INPUT = 0, OUTPUT = 1;
constexpr int A16 = 40, A17 = 41, MSBFIRST = 1, SPI_MODE0 = 0;
constexpr uint32_t HW_OCOTP_MAC1 = 0x12345678, HW_OCOTP_MAC0 = 0xABCDEF01;
inline uint32_t clockMs = 0;
inline int pins[64] = {}, ccRaw = 150;
inline uint32_t esr[3] = {}, mb[3][16] = {};
inline uint32_t millis() { return clockMs; }
inline void delay(unsigned n) { clockMs += n; }
inline void delayMicroseconds(unsigned) {}
inline void digitalWrite(unsigned pin, int value) { pins[pin] = value; }
inline void digitalWriteFast(unsigned pin, int value) { digitalWrite(pin, value); }
inline int digitalRead(unsigned pin) { return pins[pin]; }
inline int digitalReadFast(unsigned pin) { return digitalRead(pin); }
inline void pinMode(unsigned, int) {}
inline int analogRead(unsigned) { return ccRaw; }
inline void analogReadResolution(unsigned) {}
struct FakeSerial {
  bool connected = true;
  size_t room = 512, writeLimit = 512;
  std::deque<char> input;
  std::string output;
  explicit operator bool() const { return connected; }
  void begin(unsigned) {}
  int available() const { return input.size(); }
  int read() { if (input.empty()) return -1; int c = input.front(); input.pop_front(); return c; }
  int availableForWrite() const { return room; }
  size_t write(const uint8_t *data, size_t n) {
    n = std::min(n, std::min(room, writeLimit));
    output.append(reinterpret_cast<const char *>(data), n);
    return n;
  }
  void feed(const std::string &s) { for (char c : s) input.push_back(c); }
};
inline FakeSerial Serial;
struct SPISettings { SPISettings(uint32_t, int, int) {} };
struct FakeSPI {
  unsigned transfers = 0, transactions = 0;
  std::deque<uint8_t> incoming;
  void begin() {}
  void setMISO(int) {}
  void beginTransaction(SPISettings) { ++transactions; }
  void endTransaction() { --transactions; }
  uint8_t transfer(uint8_t value) {
    ++transfers;
    if (incoming.empty()) return value;
    const uint8_t result = incoming.front(); incoming.pop_front(); return result;
  }
};
inline FakeSPI SPI, SPI1;
struct FakeEEPROM {
  uint8_t data[64] = {};
  uint8_t read(unsigned n) { return data[n]; }
  void update(unsigned n, uint8_t v) { data[n] = v; }
};
inline FakeEEPROM EEPROM;
constexpr uint32_t CAN1 = 0, CAN2 = 1, CAN3 = 2;
constexpr int RX_SIZE_256 = 256, TX_SIZE_16 = 16;
constexpr uint32_t FLEXCAN_MB_CODE_TX_INACTIVE = 8;
#define FLEXCANb_ESR1(bus) (esr[bus])
#define FLEXCANb_MAXMB_SIZE(bus) (16)
#define FLEXCANb_MBn_CS(bus, i) (mb[bus][i])
#define FLEXCAN_get_code(value) (value)
struct CAN_message_t {
  uint32_t id = 0;
  struct { bool extended = false, remote = false, overrun = false; } flags;
  uint8_t len = 0, buf[8] = {};
};
template <uint32_t Bus, int Rx, int Tx> struct FlexCAN_T4 {
  unsigned writes = 0;
  std::deque<CAN_message_t> incoming;
  void begin() { incoming.clear(); for (auto &r : mb[Bus]) r = 8; esr[Bus] = 0; }
  void setBaudRate(uint32_t) {}
  void enableFIFO() {}
  int write(const CAN_message_t &) { ++writes; return 1; }
  int read(CAN_message_t &m) {
    if (incoming.empty()) return 0;
    m = incoming.front(); incoming.pop_front(); return 1;
  }
};
enum class DataBitRateFactor { x1 };
struct ACAN2517FDSettings {
  enum { OSC_40MHz, Normal20B };
  int mRequestedMode = 0, mDriverReceiveFIFOSize = 0;
  ACAN2517FDSettings(int, uint32_t, DataBitRateFactor) {}
};
struct CANFDMessage {
  enum { CAN_DATA, CAN_REMOTE, CANFD_WITH_BIT_RATE_SWITCH };
  uint32_t id = 0;
  bool ext = false;
  int type = CAN_DATA;
  uint8_t len = 0, data[64] = {};
};
struct ACAN2517FD {
  uint32_t initError = 0, errors = 0;
  bool running = false;
  std::deque<CANFDMessage> incoming;
  ACAN2517FD(int, FakeSPI &, int) {}
  uint32_t begin(ACAN2517FDSettings, void (*)()) { running = !initError; return initError; }
  bool end() { running = false; incoming.clear(); return true; }
  void isr() {}
  bool tryToSend(const CANFDMessage &) { return running; }
  bool receive(CANFDMessage &m) {
    if (incoming.empty()) return false;
    m = incoming.front(); incoming.pop_front(); return true;
  }
  uint8_t hardwareReceiveBufferOverflowCount() const { return 0; }
  uint32_t errorCounters() { return errors; }
};
