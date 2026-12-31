// Dynamic values and host calls for Bled-generated x86-64 programs.
// Native functions and their control flow live in the application. No bytecode,
// executable memory allocation, user code loading, or external compiler.
// All exports are noexcept and keep C++ objects inside this module.
#include "host.hpp"
#include <algorithm>
#include <array>
#include <cstdio>
#include <exception>
#include <iostream>
#include <limits>
#include <optional>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#define NOMINMAX
#include <windows.h>
#include <shellapi.h>
#endif

namespace {
using namespace bt;
using U=std::uint32_t;
struct Scope {
    Frame trace;
    size_t base,top;
    Scope(const char* name,size_t n,size_t end):trace(name),base(n),top(end){}
};
struct Values {
    std::vector<V> literals,stack;
    std::array<std::optional<Scope>,384> scopes{};
    size_t depth=0;
    std::exception_ptr pending;
    std::uint64_t budget=3000000000ULL;
    Scope& scope(){
        if(!depth)error("direct: missing call frame");
        return *scopes[depth-1];
    }
    const V& literal(U index)const{
        if(index>=literals.size())error("direct: literal outside table");
        return literals[index];
    }
    size_t first(size_t count)const{
        auto floor=depth?scopes[depth-1]->top:0;
        if(stack.size()<floor||stack.size()-floor<count)error("direct: operand stack underflow");
        return stack.size()-count;
    }
    V& slot(size_t index){
        const auto& f=scope();
        if(index>=f.top-f.base)error("direct: variable outside frame");
        return stack[f.base+index];
    }
    void push(V v){stack.push_back(std::move(v));}
    void replace(size_t start,V value){
        stack.resize(start);
        push(std::move(value));
    }
    void drop_scope(){
        auto n=scope().base;
        stack.resize(n);scopes[--depth].reset();
    }
};
thread_local Values v;
template<bool Count=true,class Fn>
int checked(Fn fn) noexcept{
    try{
        if(v.pending)return -1;
        if constexpr(Count){
            if(!v.budget)error("direct: tool instruction limit");
            --v.budget;
        }
        return fn();
    }catch(...){v.pending=std::current_exception();return -1;}
}
void literals(const unsigned char* src,U len,U count){
    need(count>=3&&count<=262144&&len<=32u*1024*1024,"direct: invalid pool shape");
    auto& pool=v.literals;
    pool.reserve(count);pool.emplace_back();pool.emplace_back(false);pool.emplace_back(true);
    size_t pos=0;
    auto field=[&](unsigned n){
        if(len-pos<n)error("direct: short literal");
        std::uint64_t val=0;
        for(unsigned i=0;i<n;++i)val|=std::uint64_t(src[pos++])<<(8*i);
        return val;
    };
    for(U i=3;i<count;++i){
        auto tag=field(1);
        if(tag=='i')pool.emplace_back(i64(field(8)));
        else if(tag=='s'){
            auto n=field(4);
            if(n>3499||n>len-pos)error("direct: invalid string length");
            string value(reinterpret_cast<const char*>(src+pos),size_t(n));
            utf8(value);pool.emplace_back(std::move(value));pos+=size_t(n);
        }else error("direct: invalid literal tag");
    }
    need(pos==len,"direct: trailing literal data");
}
#ifdef _WIN32
V arguments(){
    int count=0;
    auto raw=CommandLineToArgvW(GetCommandLineW(),&count);
    need(raw&&count>0,"direct: arguments unavailable");
    auto release=[](wchar_t** p){LocalFree(p);};
    std::unique_ptr<wchar_t*,decltype(release)> dispose(raw,release);
    V args(V::List);
    for(int i=1;i<count;++i){
        int n=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,raw[i],-1,nullptr,0,nullptr,nullptr);
        need(n>0,"direct: invalid argument text");
        string value(size_t(n),'\0');
        need(n==WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,raw[i],-1,value.data(),n,nullptr,nullptr),
            "direct: argument conversion failed");
        value.pop_back();args.push(V(std::move(value)));
    }
    return args;
}
#else
V arguments(int count,const char* const* raw){
    need(raw&&count>0,"direct: arguments unavailable");
    V args(V::List);
    for(int i=1;i<count;++i){
        need(raw[i]!=nullptr,"direct: missing argument text");
        string value(raw[i]);utf8(value);
        args.push(V(std::move(value)));
    }
    return args;
}
#endif
int shortcut(bool target){
    auto& a=v.stack[v.first(1)];
    if(a.truth()==target){a=V(target);return 1;}
    v.stack.pop_back();return 0;
}
} // namespace

#ifdef _WIN32
#define VALUES_API extern "C" __declspec(dllexport) int
VALUES_API BledV1Begin(const unsigned char* p,U size,U count,U version) noexcept{
    _setmode(_fileno(stdout),_O_BINARY);_setmode(_fileno(stderr),_O_BINARY);
#else
#define VALUES_API extern "C" __attribute__((visibility("default"))) int
VALUES_API BledV1Begin(const unsigned char* p,U size,U count,U version,int argc,const char* const* argv) noexcept{
#endif
    return checked<false>([&](){
        need(version==1&&v.literals.empty(),"direct: runtime version or initialization");
        literals(p,size,count);
#ifdef _WIN32
        v.push(arguments());
#else
        v.push(arguments(argc,argv));
#endif
        return 0;
    });
}
VALUES_API BledV1End() noexcept{
    int rc=2;
    try{
        if(v.pending)std::rethrow_exception(v.pending);
        need(!v.depth&&v.stack.size()==1,"direct: missing result");
        const V& result=v.stack.back();
        rc=result.t==V::Nil?0:int(result.num());
    }catch(const std::exception& e){std::cerr<<"bledc: "<<e.what()<<'\n';}
     catch(...){std::cerr<<"bledc: host failure\n";}
    std::cout.flush();std::cerr.flush();
#ifdef _WIN32
    // The PE entry point has no CRT startup around it. End the whole
    // application with the Bled result, including diagnostic failures.
    ExitProcess(static_cast<UINT>(rc));
#else
    // The ELF entry point supplies a main callback to the system C runtime.
    return rc;
#endif
}
VALUES_API BledV1Enter(U name,U args,U count) noexcept{
    return checked<false>([&](){
        const string& id=v.literal(name).str();
        if(v.depth>=v.scopes.size())error("call depth exceeded in "+id);
        if(count>4096||args>count||args>128)error("direct: variable count");
        size_t begin=v.first(args),end=begin+count;
        v.stack.resize(end);
        v.scopes[v.depth].emplace(id.c_str(),begin,end);
        ++v.depth;return 0;
    });
}
VALUES_API BledV1Abort() noexcept{
    if(v.depth)v.drop_scope();
    return -1;
}
VALUES_API BledV1Return() noexcept{
    int status=checked([](){
        size_t off=v.first(1);
        if(off!=v.scope().top)error("direct: result count");
        V r=std::move(v.stack[off]);v.drop_scope();v.push(std::move(r));return 0;
    });
    if(status<0)return BledV1Abort();
    return 0;
}
VALUES_API BledV1Attempt() noexcept{
    auto fail=std::exchange(v.pending,{});
    return checked<false>([&](){
        if(!fail){
            auto index=v.first(1);
            v.stack[index]=accepted(std::move(v.stack[index]));
        }else{
            try{std::rethrow_exception(fail);}
            catch(const Rejected& e){v.push(rejected(e));}
        }
        return 0;
    });
}
VALUES_API BledV1Tick() noexcept{return checked([](){return 0;});}
VALUES_API BledV1Const(U n) noexcept{return checked([&](){v.push(v.literal(n));return 0;});}
VALUES_API BledV1Load(U n) noexcept{return checked([&](){v.push(v.slot(n));return 0;});}
VALUES_API BledV1Store(U n) noexcept{
    return checked([&](){
        size_t a=v.first(1);v.slot(n)=std::move(v.stack[a]);v.stack.pop_back();return 0;
    });
}
VALUES_API BledV1Drop() noexcept{
    return checked([](){v.first(1);v.stack.pop_back();return 0;});
}
VALUES_API BledV1Array(U n) noexcept{
    return checked([&](){
        V out(V::List);auto first=v.first(n);
        for(size_t i=first;i<v.stack.size();++i)out.push(v.stack[i]);
        v.replace(first,std::move(out));return 0;
    });
}
VALUES_API BledV1Map(U n) noexcept{
    return checked([&](){
        if(n%2)error("direct: odd map length");
        V out(V::Map);auto first=v.first(n);
        for(size_t i=first;i<v.stack.size();i+=2){
            const auto& key=v.stack[i];
            if(out.has(key))error("duplicate key: "+key.str());
            out.set(key,v.stack[i+1]);
        }
        v.replace(first,std::move(out));return 0;
    });
}
VALUES_API BledV1At() noexcept{
    return checked([](){
        auto a=v.first(2);v.replace(a,v.stack[a].at(v.stack[a+1]));return 0;
    });
}
VALUES_API BledV1Binary(U n) noexcept{
    return checked([&](){
        auto a=v.first(2);v.replace(a,binary(v.literal(n).str(),{v.stack[a],v.stack[a+1]}));return 0;
    });
}
VALUES_API BledV1Unary(U n) noexcept{
    return checked([&](){
        auto& x=v.stack[v.first(1)];x=unary(v.literal(n).str(),x);return 0;
    });
}
VALUES_API BledV1Host(U n,U argc) noexcept{
    return checked([&](){
        auto first=v.first(argc);
        auto args=std::span<const V>(v.stack).subspan(first);
        v.replace(first,dispatch(v.literal(n).str(),args));return 0;
    });
}
VALUES_API BledV1False() noexcept{
    return checked([](){
        int branch=!v.stack[v.first(1)].truth();v.stack.pop_back();return branch;
    });
}
VALUES_API BledV1And() noexcept{return checked([](){return shortcut(false);});}
VALUES_API BledV1Or() noexcept{return checked([](){return shortcut(true);});}
VALUES_API BledV1Bool() noexcept{
    return checked([](){auto& x=v.stack[v.first(1)];x=V(x.truth());return 0;});
}
VALUES_API BledV1Snapshot(U n) noexcept{
    return checked([&](){
        V copy(V::List);
        for(auto& x:v.stack[v.first(1)].items())copy.push(x);
        v.slot(n)=std::move(copy);v.slot(size_t(n)+1)=V(0);v.stack.pop_back();return 0;
    });
}
VALUES_API BledV1Next(U n) noexcept{
    return checked([&](){
        const auto& xs=v.slot(n).items();auto i=v.slot(size_t(n)+1).num();
        if(i<0||size_t(i)>xs.size())error("direct: invalid iterator index");
        bool more=size_t(i)<xs.size();
        if(more){v.slot(size_t(n)+2)=xs[size_t(i)];v.slot(size_t(n)+1)=V(i+1);}
        v.push(V(more));return 0;
    });
}
