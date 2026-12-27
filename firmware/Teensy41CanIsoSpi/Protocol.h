// SPDX-FileCopyrightText: 2026 gokberkkatirci
// SPDX-License-Identifier: MIT

#pragma once

#include <stddef.h>
#include <stdint.h>

namespace adapter {

inline int digit(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

inline bool number(const char *text, uint32_t base, uint32_t limit, uint32_t &value) {
  if (!*text || base < 2 || base > 16) return false;
  value = 0;
  for (; *text; ++text) {
    const int d = digit(*text);
    // Check d before subtracting: an unsigned limit - d can otherwise wrap.
    if (d < 0 || static_cast<uint32_t>(d) >= base ||
        static_cast<uint32_t>(d) > limit ||
        value > (limit - static_cast<uint32_t>(d)) / base) return false;
    value = value * base + static_cast<uint32_t>(d);
  }
  return true;
}

// Single main-loop producer/consumer; never access this queue from an ISR.
template <typename T, size_t Capacity> class Queue {
 public:
  bool push(const T &value) {
    if (size_ == Capacity) return false;
    data_[(head_ + size_) % Capacity] = value;
    ++size_;
    return true;
  }
  bool pop(T &value) {
    if (!size_) return false;
    value = data_[head_];
    head_ = (head_ + 1) % Capacity;
    --size_;
    return true;
  }
  size_t size() const { return size_; }
  void clear() { head_ = size_ = 0; }

 private:
  static_assert(Capacity > 0, "Queue must hold at least one item");
  T data_[Capacity] = {};
  size_t head_ = 0;
  size_t size_ = 0;
};

}  // namespace adapter
