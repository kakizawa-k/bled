// Bled tool dialect. The bootstrap host exposes values and OS primitives only.
// There is no Python launcher, schema interpreter, or BLEX emitter in this host.
#pragma once
#include <cstdint>
#include <initializer_list>
#include <memory>
#include <stdexcept>
#include <string>
#include <span>
#include <string_view>
#include <vector>
#include <utility>

namespace bt {
using std::string;
using std::string_view;
using i64 = std::int64_t;
[[noreturn]] void error(const string&);
void need(bool, const string&);
// Tool-language diagnostics are distinct from host invariant or resource
// failures. Only an explicit fail or unsuccessful require is recoverable.
struct Rejected final : std::runtime_error {
    string reason;
    Rejected(const string& why, const string& traced) : std::runtime_error(traced), reason(why) {}
};
struct Heap;
struct V {
    enum Type : unsigned char { Nil, Bool, Int, Real, Str, List, Map, Buffer } t = Nil;
    i64 i = 0;
    std::shared_ptr<Heap> h;
    V() = default;
    explicit V(bool x) : t(Bool), i(x) {}
    explicit V(i64 x) : t(Int), i(x) {}
    explicit V(int x) : V(i64(x)) {}
    explicit V(double x);
    explicit V(string x);
    explicit V(const char* x) : V(string(x)) {}
    explicit V(Type);
    const string& str() const;
    i64 num() const;
    double real() const;
    size_t size() const;
    bool truth() const;
    string kind() const;
    string text() const;
    V at(const V&) const;
    V get(const V&, V otherwise) const;
    bool has(const V&) const;
    void set(const V&,const V&) const;
    void push(const V&) const;
    const std::vector<V>& items() const;
    bool eq(const V&, unsigned depth=0) const;
};
using Args = std::initializer_list<V>;
inline V arg(Args a, size_t i) {
    if (i>=a.size()) error("missing parameter");
    return a.begin()[i];
}
inline V lit(const char* data, size_t n){return V(string(data,n));}
template<size_t N> inline V lit(const char(&data)[N]) {return lit(data,N-1);}
V list(Args);
V object(Args);
V binary(string_view, Args);
V unary(string_view, const V&);
V host(string_view, Args);
V dispatch(string_view,std::span<const V>);
V host_signatures();
V b_main(Args);
V accepted(V);
V rejected(const Rejected&);
V attempt_call(V (*)(Args), Args);
struct Frame { Frame(const char*); ~Frame(); };
string read_file(const string&);
void write_new(const string&, const string&);
void utf8(const string&);
} // namespace bt
