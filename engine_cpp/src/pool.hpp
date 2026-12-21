// AirlineSim C++ engine (to-do 452, step 5). pool.hpp: a few worker threads that share out the calls f(0) ... f(count-1).
// run() returns when every call is done; the calling thread takes its share. What the calls return must not depend on
// which thread ran them or in what order: each writes only its own slot, and the caller reads the slots in order.
#pragma once
#include <atomic>
#include <condition_variable>
#include <exception>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace asim {

class Pool {
public:
    explicit Pool(int threads) {
        for (int i = 1; i < threads; i++) workers_.emplace_back([this] { loop(); });
    }
    ~Pool() {
        { std::lock_guard<std::mutex> l(m_); stop_.store(true); }
        wake_.notify_all();
        for (std::thread& t : workers_) t.join();
    }
    Pool(const Pool&) = delete;
    Pool& operator=(const Pool&) = delete;
    int threads() const { return (int)workers_.size() + 1; }
    // The calls are short (tens of microseconds), so a worker that has just finished keeps looking for the next job for
    // a moment before it goes to sleep, and the caller waits for the last call by looking, not by sleeping.
    void run(int count, const std::function<void(int)>& f) {
        if (count <= 0) return;
        // no worker is inside a job now (the last run waited for that), and none can step in while open_ is false
        error_ = nullptr;
        f_ = &f; count_ = count;
        left_.store(count);
        next_.store(0);
        job_.fetch_add(1);
        open_.store(true);
        if (sleepers_.load() > 0) { std::lock_guard<std::mutex> l(m_); wake_.notify_all(); }
        work();
        while (left_.load() > 0) pause();
        open_.store(false);
        while (active_.load() > 0) pause();
        if (error_) std::rethrow_exception(error_);
    }

private:
    static void pause() {
#if defined(__x86_64__) || defined(__i386__)
        __builtin_ia32_pause();
#else
        std::this_thread::yield();
#endif
    }
    void work() {
        for (;;) {
            int i = next_.fetch_add(1);
            if (i >= count_) return;
            try { (*f_)(i); } catch (...) { std::lock_guard<std::mutex> l(m_); if (!error_) error_ = std::current_exception(); }
            left_.fetch_sub(1);
        }
    }
    void loop() {
        long seen = 0;
        for (;;) {
            long j = seen;
            for (int spin = 0; spin < 20000 && (j = job_.load()) == seen && !stop_.load(); spin++) pause();
            if (j == seen) {
                std::unique_lock<std::mutex> l(m_);
                sleepers_.fetch_add(1);
                wake_.wait(l, [&] { return stop_.load() || job_.load() != seen; });
                sleepers_.fetch_sub(1);
                j = job_.load();
            }
            if (stop_.load()) return;
            // step in only while the caller holds the job open: it closes the job and then waits for active_ to reach 0
            active_.fetch_add(1);
            if (open_.load() && job_.load() == j) work();
            active_.fetch_sub(1);
            seen = j;
        }
    }
    std::vector<std::thread> workers_;
    std::mutex m_;
    std::condition_variable wake_;
    const std::function<void(int)>* f_ = nullptr;
    int count_ = 0;
    std::atomic<int> next_{0}, left_{0}, active_{0}, sleepers_{0};
    std::atomic<long> job_{0};
    std::atomic<bool> stop_{false}, open_{false};
    std::exception_ptr error_;
};

}  // namespace asim
