// AirlineSim C++ engine (to-do 452). json.hpp: a JSON value that keeps what Python's json module keeps, so that a save
// read and written here is byte for byte the file Python writes:
//   * whole numbers and decimal numbers stay apart (1 and 1.0), decimal numbers print as Python's repr does;
//   * an object keeps its keys in the order they were added, as a Python dict does;
//   * text is written as json.dump(..., ensure_ascii=False, separators=(",", ":")) writes it.
#pragma once
#include <atomic>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

namespace asim {

class Value;
using Array = std::vector<Value>;

// an object: entries in insertion order; a key deleted leaves the order of the rest; a key set again keeps its place
class Object {
public:
    using Entry = std::pair<std::string, Value>;
    Object();
    Object(const Object&);
    Object& operator=(const Object&);
    Object(Object&&) noexcept;
    Object& operator=(Object&&) noexcept;
    ~Object();
    size_t size() const;
    bool empty() const { return size() == 0; }
    const Value* find(std::string_view key) const;
    Value* find(std::string_view key);
    Value& operator[](std::string_view key);          // adds a null at the end when the key is new
    bool erase(std::string_view key);
    void clear();
    std::vector<Entry>::const_iterator begin() const;
    std::vector<Entry>::const_iterator end() const;
    std::vector<Entry>::iterator begin();
    std::vector<Entry>::iterator end();
private:
    long index_of(std::string_view key) const;
    long index_of_slow(std::string_view key) const;
    void build_index() const;
    std::vector<Entry> items_;
    void drop_index();
    // built once an object grows past 12 keys: a table of slots, each 0 or an entry's number + 1. Several threads may
    // read one object at once (the fare searches shared out over the cores), and the first lookup builds the table: it is
    // built aside and put in place whole, so no reader ever sees it half filled (the stop "KeyError: Price", build 86)
    mutable std::atomic<std::vector<uint32_t>*> index_{nullptr};
};

class Value {
public:
    enum Type : uint8_t { Null, Bool, Int, Float, Str, Arr, Obj };
    Value() : type_(Null), i_(0) {}
    Value(bool b) : type_(Bool), i_(b) {}
    Value(int v) : type_(Int), i_(v) {}
    Value(int64_t v) : type_(Int), i_(v) {}
    Value(double v) : type_(Float), d_(v) {}
    Value(const char* s);
    Value(std::string s);
    Value(Array a);
    Value(Object o);
    Value(const Value&);
    Value(Value&&) noexcept;
    Value& operator=(const Value&);
    Value& operator=(Value&&) noexcept;
    ~Value();

    Type type() const { return type_; }
    bool is_null() const { return type_ == Null; }
    bool is_number() const { return type_ == Int || type_ == Float; }
    bool as_bool() const { return i_ != 0; }
    int64_t as_int() const { return type_ == Float ? (int64_t)d_ : i_; }
    double as_double() const { return type_ == Float ? d_ : (double)i_; }
    const std::string& as_string() const { return *s_; }
    std::string& as_string() { return *s_; }
    const Array& as_array() const { return *a_; }
    Array& as_array() { return *a_; }
    const Object& as_object() const { return *o_; }
    Object& as_object() { return *o_; }
    bool operator==(const Value& o) const;             // as Python's ==: 1 == 1.0, objects whatever their order
    bool operator!=(const Value& o) const { return !(*this == o); }

private:
    void destroy();
    Type type_;
    union { int64_t i_; double d_; std::string* s_; Array* a_; Object* o_; };
};

struct ParseError { std::string what; size_t at; };
Value parse(std::string_view text);                    // throws ParseError
// text -> double, correctly rounded; 0 good, 1 out of range (too large), 2 not a number. std::from_chars where the
// library has it for double; where it has not (Apple's libc++ before Xcode 16; or build with -DASIM_STRTOD to try this
// way anywhere) strtod in the "C" locale, which is correctly rounded as well
int read_double(const char* b, const char* e, double& d);
std::string dump(const Value& v);                      // as Python: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
void dump_to(const Value& v, std::string& out);
std::string float_repr(double x);                      // Python's repr(x)

}  // namespace asim
