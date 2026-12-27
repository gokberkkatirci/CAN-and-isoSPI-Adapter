// SPDX-FileCopyrightText: 2026 gokberkkatirci
// SPDX-License-Identifier: MIT

#include <cassert>
#include <iostream>
#include <limits>
#include "../../Teensy41CanIsoSpi/Teensy41CanIsoSpi.ino"

std::string command(const std::string &text) {
  assert(!responseSize);
  char line[LineCapacity];
  assert(text.size() < sizeof(line));
  std::strcpy(line, text.c_str());
  runCommand(line);
  std::string result(response, responseSize);
  responseSize = responseOffset = 0;
  return result;
}

void makeBlocks(adapter::BmsFamily family, size_t count, uint8_t *bytes) {
  std::memset(bytes, 0xFF, adapter::ProbeBytes);
  for (size_t i = 0; i < count; ++i) {
    uint8_t *block = bytes + 8 * i;
    for (unsigned j = 0; j < 6; ++j) block[j] = static_cast<uint8_t>(i + j);
    if (family == adapter::BmsFamily::Adbms6830b) block[1] = 3 << 1;
    const uint16_t pec = family == adapter::BmsFamily::Adbms1818
        ? adapter::pec15(block, 6) : adapter::pec10Read(block, 6, 23);
    block[6] = static_cast<uint8_t>(pec >> 8);
    if (family == adapter::BmsFamily::Adbms6830b) block[6] |= 23 << 2;
    block[7] = static_cast<uint8_t>(pec);
  }
}

void queueProbe(adapter::BmsFamily family, size_t count) {
  uint8_t bytes[adapter::ProbeBytes];
  makeBlocks(family, count, bytes);
  for (unsigned repeat = 0; repeat < 3; ++repeat) {
    for (unsigned j = 0; j < 4; ++j) SPI.incoming.push_back(0xFF);
    for (auto byte : bytes) SPI.incoming.push_back(byte);
  }
}

int main() {
  uint32_t value = 0;
  for (uint32_t n = 0; n < 10000; ++n) {
    const std::string text = std::to_string(n);
    assert(adapter::number(text.c_str(), 10, 6, value) == (n <= 6));
  }
  assert(adapter::number("4294967295", 10, UINT32_MAX, value) && value == UINT32_MAX);
  assert(!adapter::number("4294967296", 10, UINT32_MAX, value));
  assert(!adapter::number("FFFFFFFFF", 16, UINT32_MAX, value));
  assert(!adapter::number("-1", 10, 6, value));
  assert(!adapter::number("", 10, 6, value));
  assert(!adapter::number("7", 10, 6, value));
  adapter::Queue<int, 2> queue;
  int v = 0;
  assert(!queue.pop(v)); assert(queue.push(1)); assert(queue.push(2));
  assert(!queue.push(3)); assert(queue.pop(v) && v == 1);
  assert(queue.push(3)); assert(queue.pop(v) && v == 2);
  assert(queue.pop(v) && v == 3); assert(!queue.pop(v));

  pins[CanPowerFault] = HIGH;
  setup();
  for (auto pin : CanEnablePin) assert(pins[pin] == LOW);
  assert(command("PING") == "OK CAN6-ISOSPI6 1\n");
  for (const char *bad : {"0", "7", "8", "9", "4294967296", "-1"}) {
    assert(command(std::string("CAN OPEN ") + bad + " 500") == "ERR can-channel\n");
    assert(command(std::string("CAN RX ") + bad) == "ERR can-channel\n");
    assert(command(std::string("CAN STATS ") + bad) == "ERR can-channel\n");
  }
  assert(command("CAN OPEN 1 500 FORCE") == "ERR syntax\n");
  assert(command("CAN OPEN 1 500") == "OK CAN1 500 ACTIVE\n");
  assert(command("CAN OPEN 2 500") == "OK CAN2 500 ACTIVE\n");
  assert(command("CAN OPEN 3 500").find("ERR usb-power-budget") == 0);
  assert(command("CAN TX 1 S 800 AA") == "ERR can-frame\n");
  assert(command("CAN TX 1 S 123 -") == "OK QUEUED\n");
  for (auto &r : mb[0]) r = 0;
  assert(command("CAN TX 1 S 123 AA") == "ERR can-write\n");
  CAN_message_t frame; frame.id = 0x123; frame.len = 2;
  for (int i = 0; i < 140; ++i) flex1.incoming.push_back(frame);
  for (int i = 0; i < 9; ++i) serviceCanReceive();
  assert(rxReceived[0] == 140 && rxDropped[0] == 12 && rxQueue[0].size() == 128);
  assert(command("CAN RX 1") == "OK RX 1 S 123 0000\n");
  esr[0] = 0x20; serviceCanFaults();
  assert(busOff[0] && canRate[0] == 0 && pins[CanEnablePin[0]] == LOW);
  assert(rxQueue[0].size() == 0);
  assert(command("CAN CLOSE ALL") == "OK CLOSED\n");
  ccRaw = 300;
  assert(command("CAN OPEN 4 500") == "OK CAN4 500 ACTIVE\n");
  mcp4.errors = 1UL << 21; serviceCanFaults();
  assert(busOff[3] && !mcp4.running && canRate[3] == 0);
  mcp4.errors = 0;
  mcp5.initError = 1;
  assert(command("CAN OPEN 5 500").find("ERR can-init") == 0);
  assert(!canRate[4] && pins[CanEnablePin[4]] == LOW);
  assert(command("ISO XFER 7 1000000 1 AA") == "ERR iso-arguments\n");
  assert(command("ISO XFER 1 1000000 33 AA") == "ERR iso-arguments\n");
  assert(command("ISO XFER 1 1000000 1 AA55") == "OK ISO 1 AA55\n");
  assert(SPI.transactions == 0 && pins[IsoCs[0]] == HIGH);
  const std::string maxPayload(IsoLimit * 2, 'A');
  assert(command("ISO XFER 6 1000000 0 " + maxPayload) == "OK ISO 6 " + maxPayload + "\n");
  assert(command("ISO XFER 6 1000000 0 " + maxPayload + "AA") == "ERR iso-arguments\n");
  assert(command("ID SET bench-1").find("LABEL=bench-1") != std::string::npos);
  assert(command("ID SET bad/name") == "ERR label-chars\n");
  EEPROM.data[1] = '\n';
  assert(command("ID").find("LABEL=-") != std::string::npos);

  // PEC15 checks use a published independent vector (1818 Rev. B, Table 45).
  const uint8_t commandOne[2] = {0, 1}, readA[2] = {0, 4};
  assert(adapter::pec15(commandOne, 2) == 0x3D6E);
  assert(adapter::pec15(readA, 2) == 0x07C2);
  uint8_t blocks[adapter::ProbeBytes];
  for (auto family : {adapter::BmsFamily::Adbms1818, adapter::BmsFamily::Adbms6830b}) {
    for (size_t n : {size_t(1), size_t(6), size_t(32)}) {
      makeBlocks(family, n, blocks);
      assert(adapter::countBmsBlocks(family, blocks) == static_cast<int>(n));
      blocks[3] ^= 1; assert(adapter::countBmsBlocks(family, blocks) < 0);
    }
    makeBlocks(family, 33, blocks); assert(adapter::countBmsBlocks(family, blocks) == -3);
  }
  makeBlocks(adapter::BmsFamily::Adbms6830b, 1, blocks);
  blocks[6] ^= 4; assert(!adapter::validBmsBlock(adapter::BmsFamily::Adbms6830b, blocks));
  assert(command("BMS SCAN 1 UNKNOWN") == "ERR bms-family-unsupported\n");
  assert(command("BMS GROUP 1 A") == "ERR bms-scan-required\n");
  queueProbe(adapter::BmsFamily::Adbms6830b, 6);
  assert(command("BMS SCAN 1 AUTO").find("COUNT=6 CELLS_PER_IC=16 ID=SID-VERIFIED") != std::string::npos);
  queueProbe(adapter::BmsFamily::Adbms6830b, 1);
  assert(command("BMS SCAN 1 AUTO").find("ERR bms-topology-changed") == 0);
  assert(!bmsValid[0] && bmsCount[0] == 6);
  assert(command("BMS RESET 1") == "OK BMS RESET\n");
  queueProbe(adapter::BmsFamily::Adbms1818, 1);
  assert(command("BMS SCAN 1 ADBMS1818").find("COUNT=1 CELLS_PER_IC=18 ID=USER-SELECTED") != std::string::npos);
  queueProbe(adapter::BmsFamily::Adbms1818, 1);
  makeBlocks(adapter::BmsFamily::Adbms1818, 1, blocks);
  for (unsigned i = 0; i < 4; ++i) SPI.incoming.push_back(0xFF);
  for (unsigned i = 0; i < 16; ++i) SPI.incoming.push_back(blocks[i]);
  assert(command("BMS GROUP 1 A").find("OK BMSREG 1 GROUP=A COUNT=1 RAW=") == 0);
  assert(SPI.incoming.empty());
  assert(command("BMS SCAN 1 ADBMS1818").find("ERR bms-probe") == 0);
  assert(!bmsValid[0]);

  // Host backpressure must not block shared-fault shutdown or execute a
  // second queued command before the first response is transmitted.
  command("CAN OPEN 1 500");
  Serial.room = 0; Serial.feed("PING\nCAN OPEN 2 500\n");
  loop(); assert(responseSize && !canRate[1]);
  pins[CanPowerFault] = LOW; loop();
  assert(!openCount() && powerFault);
  pins[CanPowerFault] = HIGH;
  clockMs += ReplyTimeoutMs; loop(); assert(usbStalled);
  Serial.room = 512; Serial.writeLimit = 3;
  for (int i = 0; i < 100; ++i) loop();
  assert(!openCount());
  assert(Serial.output.find("OK CAN6-ISOSPI6 1\n") == 0);
  assert(Serial.output.find("ERR usb-stalled-reconnect\n") != std::string::npos);
  Serial.connected = false; loop(); assert(!usbStalled && !openCount());
  Serial.connected = true;
  assert(command("CAN OPEN 1 500").find("OK CAN1") == 0);
  assert(command("CAN OPEN 2 500").find("OK CAN2") == 0);
  assert(command("CAN OPEN 3 500").find("OK CAN3") == 0);
  ccRaw = 150; serviceCanFaults(); assert(budgetFault && !openCount());
  Serial.writeLimit = 512; Serial.feed(std::string(LineCapacity + 44, 'X') + "\nPING\n");
  Serial.output.clear();
  for (int i = 0; i < 40; ++i) loop();
  assert(Serial.output == "ERR invalid-line\nOK CAN6-ISOSPI6 1\n");
  std::cout << "PASS: parser, bounds, queues, CAN faults, USB backpressure, isoSPI framing, BMS chains/PEC, labels\n";
}
