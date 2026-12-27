// SPDX-FileCopyrightText: 2026 gokberkkatirci
// SPDX-License-Identifier: MIT

#pragma once

#include <stddef.h>
#include <stdint.h>

namespace adapter {
// Public protocols: ADBMS1818 Rev. B, and ADBMS6830B Rev. 0.
// A selected protocol is not, by itself, proof of the silicon model.
enum class BmsFamily { None, Adbms1818, Adbms6830b };
constexpr size_t MaxChain = 32;
constexpr size_t ProbeBytes = (MaxChain + 1) * 8;

inline uint16_t pec15(const uint8_t *data, size_t size) {
  uint16_t remainder = 16;
  for (size_t i = 0; i < size; ++i) {
    remainder ^= static_cast<uint16_t>(data[i]) << 7;
    for (unsigned bit = 0; bit < 8; ++bit) {
      remainder = (remainder & 0x4000) ? (remainder << 1) ^ 0x4599 : remainder << 1;
    }
  }
  return static_cast<uint16_t>(remainder << 1);
}

inline uint16_t pec10Read(const uint8_t *data, size_t size, uint8_t counter) {
  uint16_t remainder = 16;
  for (size_t i = 0; i < size; ++i) {
    remainder ^= static_cast<uint16_t>(data[i]) << 2;
    for (unsigned bit = 0; bit < 8; ++bit) {
      remainder = (remainder & 0x200) ? (remainder << 1) ^ 0x8F : remainder << 1;
    }
  }
  remainder ^= static_cast<uint16_t>(counter & 0x3F) << 4;
  for (unsigned bit = 0; bit < 6; ++bit) {
    remainder = (remainder & 0x200) ? (remainder << 1) ^ 0x8F : remainder << 1;
  }
  return remainder & 0x3FF;
}

inline bool validBmsBlock(BmsFamily family, const uint8_t *block) {
  const uint16_t received = static_cast<uint16_t>(block[6]) << 8 | block[7];
  return family == BmsFamily::Adbms1818 ? pec15(block, 6) == received
      : family == BmsFamily::Adbms6830b &&
        pec10Read(block, 6, block[6] >> 2) == (received & 0x3FF);
}

// A chain must return contiguous PEC-valid blocks followed only by idle 0xFF.
// This deliberately returns an error for an ambiguous/non-idle tail. A broken
// link can still resemble a shorter chain: retain and compare the prior count.
inline int countBmsBlocks(BmsFamily family, const uint8_t *blocks) {
  size_t count = 0;
  bool tail = false;
  for (size_t i = 0; i <= MaxChain; ++i) {
    const uint8_t *block = blocks + i * 8;
    bool idle = true;
    for (size_t j = 0; j < 8; ++j) idle = idle && block[j] == 0xFF;
    if (idle) { tail = true; continue; }
    if (tail || !validBmsBlock(family, block)) return -1;
    if (family == BmsFamily::Adbms6830b && ((block[1] >> 1) & 0x3F) != 3) return -2;
    ++count;
  }
  return count > MaxChain ? -3 : static_cast<int>(count);
}
}  // namespace adapter
