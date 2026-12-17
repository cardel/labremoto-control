// Cola circular de un productor y un consumidor sin bloqueo. En el ESP32 el
// productor es la tarea de control (nucleo 1) y el consumidor la tarea serie
// (nucleo 0); ninguna espera a la otra, asi que el envio serie no puede
// retrasar el lazo. Si la cola se llena, el elemento nuevo se descarta y se
// cuenta en perdidas().
#pragma once
#include <stdint.h>
#include <atomic>

namespace lab {

template <typename T, uint32_t N>
class ColaSpsc {
  static_assert((N & (N - 1)) == 0, "N debe ser potencia de 2");

 public:
  bool poner(const T& v) {
    uint32_t c = cabeza_.load(std::memory_order_relaxed);
    uint32_t t = cola_.load(std::memory_order_acquire);
    if (c - t >= N) { perdidas_.fetch_add(1, std::memory_order_relaxed); return false; }
    buf_[c & (N - 1)] = v;
    cabeza_.store(c + 1, std::memory_order_release);
    return true;
  }
  bool sacar(T& v) {
    uint32_t t = cola_.load(std::memory_order_relaxed);
    uint32_t c = cabeza_.load(std::memory_order_acquire);
    if (c == t) return false;
    v = buf_[t & (N - 1)];
    cola_.store(t + 1, std::memory_order_release);
    return true;
  }
  uint32_t tamano() const { return cabeza_.load() - cola_.load(); }
  uint32_t perdidas() const { return perdidas_.load(); }

 private:
  T buf_[N];
  std::atomic<uint32_t> cabeza_{0}, cola_{0}, perdidas_{0};
};

}  // namespace lab
