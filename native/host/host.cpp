#include "host.hpp"
#include <algorithm>
#include <bit>
#include <charconv>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <unordered_map>
#include <cstdio>
#include <cerrno>
#include <system_error>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <fcntl.h>
#include <io.h>
#include <share.h>
#include <sys/stat.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif

namespace fs = std::filesystem;
namespace bt {
static constexpr size_t limit = 32u*1024*1024;
static constexpr size_t max_items = 1024u*1024;
static thread_local int level = 0;
static thread_local const char* trace[384] = {};
static string traced(const string& msg){
    string s=msg;
    for(int i=level-1;i>=0 && i>=level-5;--i){
        s+=i==level-1?"\n  at ":" <- ";
        s+=trace[i];
    }
    return s;
}
[[noreturn]] void error(const string& msg){ throw std::runtime_error(traced(msg)); }
[[noreturn]] static void reject(const string& msg){ throw Rejected(msg,traced(msg)); }
V accepted(V value){return object({V("ok"),V(true),V("value"),std::move(value)});}
V rejected(const Rejected& e){return object({V("ok"),V(false),V("error"),V(e.reason)});}
V attempt_call(V (*fn)(Args),Args args){
    try{return accepted(fn(args));}
    catch(const Rejected& e){return rejected(e);}
}
void need(bool yes,const string& msg){ if(!yes) error(msg); }
Frame::Frame(const char* name){
    if(level>=384) error(string("call depth exceeded in ")+name);
    trace[level++]=name;
}
Frame::~Frame(){--level;}

struct Heap {
    string s;
    std::vector<V> values;
    std::vector<string> keys;
    std::unordered_map<string,size_t> index;
};
V::V(string x):t(Str),h(std::make_shared<Heap>()){
    need(x.size()<=limit,"string too long");h->s=std::move(x);
}
V::V(Type tag):t(tag),h(std::make_shared<Heap>()){}
V::V(double x):t(Real),i(std::bit_cast<i64>(x)){need(std::isfinite(x),"non-finite number");}
const string& V::str() const {if(t!=Str)error("expected string, got "+kind());return h->s;}
i64 V::num() const {if(t!=Int)error("expected integer, got "+kind());return i;}
double V::real() const {return t==Real?std::bit_cast<double>(i):static_cast<double>(num());}
size_t V::size() const {
    if(t==Str||t==Buffer)return h->s.size();
    if(t==List||t==Map)return h->values.size();
    error("expected collection, got "+kind());
}
const std::vector<V>& V::items() const {
    if(t!=List)error("for expects list, got "+kind());
    return h->values;
}
bool V::truth()const {
    switch(t){case Nil:return false;case Bool:case Int:return i!=0;case Real:return real()!=0;default:return size()!=0;}
}
string V::kind()const{
    static const char* names[]={"null","bool","int","float","str","list","map","buffer"};
    return names[t];
}
static string shortest(double x){
    // The stable decimal convention used in Bled's source fingerprints.
    char buf[64];
    auto [end,ec]=std::to_chars(buf,buf+64,x,std::chars_format::scientific);
    need(ec==std::errc{},"float formatting");
    string s(buf,end);
    auto p=s.find('e');
    const int exponent=std::stoi(s.substr(p+1));
    if(exponent < -4 || exponent >= 16)return s;
    string sign=std::signbit(x)?"-":"", d=s.substr(sign.size(),p-sign.size());
    if(d.size()>1)d.erase(1,1);
    int at=exponent+1;
    if(at<=0)return sign+"0."+string(-at,'0')+d;
    if(size_t(at)>=d.size())return sign+d+string(size_t(at)-d.size(),'0')+".0";
    return sign+d.substr(0,at)+"."+d.substr(at);
}
string V::text()const{
    switch(t){
    case Nil:return "null";case Bool:return i?"true":"false";
    case Int:return std::to_string(i);case Real:return shortest(real());case Str:return str();
    default:error("expected scalar, got "+kind());
    }
}
bool V::eq(const V& b,unsigned depth)const{
    if(t!=b.t)return false;
    if(depth>160)error("comparison exceeds depth limit");
    if(t==Real)return real()==b.real();
    if(!h)return i==b.i;
    if(h==b.h)return true;
    if(size()!=b.size())return false;
    if(t==Str||t==Buffer)return h->s==b.h->s;
    for(size_t j=0;j<size();++j){
        size_t k=j;
        if(t==Map){
            auto it=b.h->index.find(h->keys[j]);
            if(it==b.h->index.end())return false;
            k=it->second;
        }
        if(!h->values[j].eq(b.h->values[k],depth+1))return false;
    }
    return true;
}
static size_t pos(i64 index,size_t n,bool end=false){
    if(index<0)index+=i64(n);
    if(index<0 || size_t(index)>n || (!end && size_t(index)==n))error("index "+std::to_string(index)+" out of range "+std::to_string(n));
    return size_t(index);
}
V V::at(const V& k)const{
    if(t==Map){
        const auto& key=k.str(); auto it=h->index.find(key);
        if(it==h->index.end())error("missing key: "+key.substr(0,150));
        return h->values[it->second];
    }
    if(t==List)return h->values[pos(k.num(),size())];
    if(t==Str)return V(string(1,h->s[pos(k.num(),size())]));
    if(t==Buffer)return V(int((unsigned char)h->s[pos(k.num(),size())]));
    error("cannot index "+kind());
}
V V::get(const V& k,V otherwise)const{
    if(t==Map){ auto it=h->index.find(k.str()); return it==h->index.end()?otherwise:h->values[it->second]; }
    if(t==List && (k.num()>=i64(size())||k.num()< -i64(size())))return otherwise;
    return at(k);
}
bool V::has(const V& k)const{
    if(t==Map)return h->index.count(k.str())!=0;
    if(t==List){ for(auto& x:h->values)if(x.eq(k))return true;return false; }
    if(t==Str)return str().find(k.str())!=string::npos;
    error("cannot search "+kind());
}
void V::set(const V& key,const V& value)const{
    if(t==Map){
        auto [it,fresh]=h->index.emplace(key.str(),h->values.size());
        if(fresh){
            need(size()<max_items,"map too large");
            h->keys.push_back(key.str());h->values.push_back(value);
        }else h->values[it->second]=value;
    }else if(t==List)h->values[pos(key.num(),size())]=value;
    else if(t==Buffer){
        auto n=value.num();need(n>=0&&n<=255,"byte range");
        h->s[pos(key.num(),size())]=char(n);
    }else error("cannot assign to "+kind());
}
void V::push(const V& v)const{
    if(t!=List)error("push expects list");
    need(size()<max_items,"list too large");h->values.push_back(v);
}
V list(Args a){V x(V::List);x.h->values=a;return x;}
V object(Args a){
    need(a.size()%2==0,"object requires key-value pairs");V x(V::Map);
    for(size_t j=0;j<a.size();j+=2){
        V k=arg(a,j);if(x.has(k))error("duplicate key: "+k.str());
        x.set(k,arg(a,j+1));
    }
    return x;
}
static i64 checked(i64 a, i64 b, char op){
    constexpr i64 hi=INT64_MAX,lo=INT64_MIN; bool ok=false;
    switch(op){
    case '+':ok=b>0?a<=hi-b:a>=lo-b;if(ok)return a+b;break;
    case '-':ok=b>0?a>=lo+b:a<=hi+b;if(ok)return a-b;break;
    case '*':
        if(!a||!b)return 0;
        if(a>0?(b>0?a<=hi/b:b>=lo/a):(b>0?a>=lo/b:b>=hi/a))return a*b;
        break;
    case '/': case '%':
        need(b!=0,"division by zero");
        if(a!=lo||b!=-1)return op=='/'?a/b:a%b;
        break;
    }
    error("integer overflow");
}
static bool less(const V& a,const V& b){
    if(a.t==V::Str && b.t==V::Str)return a.str()<b.str();
    if(a.t==V::Real||b.t==V::Real)return a.real()<b.real();
    return a.num()<b.num();
}
V binary(string_view op,Args args){
    const auto& a=args.begin()[0];const auto& b=args.begin()[1];
    if(op=="==")return V(a.eq(b));
    if(op=="!=")return V(!a.eq(b));
    if(op=="<")return V(less(a,b));
    if(op==">")return V(less(b,a));
    if(op=="<=")return V(!less(b,a));
    if(op==">=")return V(!less(a,b));
    if(op=="+"&&a.t==V::Str)return V(a.str()+b.str());
    if(op=="+"&&a.t==V::List && b.t==V::List){
        need(a.size()+b.size()<=max_items,"list too large");
        V x(V::List);x.h->values=a.h->values;
        x.h->values.insert(x.h->values.end(),b.h->values.begin(),b.h->values.end());return x;
    }
    if(a.t==V::Real||b.t==V::Real){
        double x=a.real(),y=b.real();
        if(op=="+")return V(x+y);
        if(op=="-")return V(x-y);
        if(op=="*")return V(x*y);
        if(op=="/"&&y!=0)return V(x/y);
        error("invalid float operation");
    }
    i64 x=a.num(),y=b.num();
    if(op=="&")return V(x&y);
    if(op=="|")return V(x|y);
    if(op=="^")return V(x^y);
    if(op=="<<"||op==">>"){
        need(y>=0&&y<=63,"shift range");
        return V(op=="<<"?i64(std::uint64_t(x)<<y):i64(std::uint64_t(x)>>y));
    }
    return V(checked(x,y,op[0]));
}
V unary(string_view op,const V& x){
    if(op=="!")return V(!x.truth());
    if(op=="~")return V(~x.num());
    if(x.t==V::Real)return V(-x.real());
    return V(checked(0,x.num(),'-'));
}

void utf8(const string& s){
    for(size_t i=0;i<s.size();){
        unsigned c=(unsigned char)s[i++];
        if(c<128)continue;
        if(c<194 || c>=245)error("invalid UTF-8");
        int n=c<224?1:c<240?2:3;
        unsigned v=c&((1u<<(6-n))-1);
        for(int k=0;k<n;++k){
            if(i==s.size() || (s[i]&192)!=128)error("invalid UTF-8 continuation");
            v=(v<<6)|(s[i++]&63);
        }
        need((n!=2||v>=2048)&&(n!=3||v>=65536)&&!(v>=0xd800&&v<=0xdfff)&&v<=0x10ffff,"invalid Unicode scalar");
    }
}
static string codepoint(i64 x){
    need(x>=0 && x<=0x10ffff && !(x>=0xd800&&x<=0xdfff),"invalid codepoint");
    if(x<128)return string(1,char(x));
    int n=x<2048?2:x<65536?3:4;string out(n,' ');
    for(int j=n-1;j>=1;--j){out[j]=char(128|(x&63));x>>=6;}
    out[0]=char((n==2?192:n==3?224:240)|x);return out;
}
static fs::path path(const string& s){
    need(!s.empty()&&s.find('\0')==string::npos,"invalid file name");utf8(s);
    return fs::path(std::u8string(s.begin(),s.end()));
}
static string u8(const fs::path& p){auto s=p.u8string();return string((const char*)s.data(),s.size());}
string read_file(const string& name){
    auto p=path(name);
    need(!fs::is_symlink(p)&&fs::is_regular_file(p),"expected regular file: "+name);
    auto n=fs::file_size(p);need(n<=limit,"file too large: "+name);
    std::ifstream in(p,std::ios::binary);string s(size_t(n),'\0');
    if(!in.read(s.data(),std::streamsize(n))||in.peek()!=EOF)error("failed to read: "+name);
    return s;
}
void write_new(const string& name,const string& bytes){
    auto p=path(name);
#ifdef _WIN32
    int fd=-1;
    if(_wsopen_s(&fd,p.c_str(),_O_CREAT|_O_WRONLY|_O_EXCL|_O_BINARY,_SH_DENYRW,_S_IREAD|_S_IWRITE))
        error("cannot create new file: "+name);
    FILE* f=_fdopen(fd,"wb");
#else
    int fd=::open(p.c_str(),O_CREAT|O_WRONLY|O_EXCL|O_CLOEXEC,0644);
    if(fd<0)error("cannot create new file: "+name);
    FILE* f=::fdopen(fd,"wb");
#endif
    if(!f)error("cannot write "+name);
    size_t count=std::fwrite(bytes.data(),1,bytes.size(),f);
    if(std::fclose(f)!=0||count!=bytes.size())error("incomplete write: "+name);
}

struct Primitive{const char* name;int count;};
static const Primitive primitives[]={
    {"kind",1},{"size",1},{"text",1},{"number",1},{"decimal",1},{"base",2},
    {"has",2},{"get",3},{"put",3},{"keys",1},{"push",2},{"pop",1},
    {"slice",3},{"find",3},{"split",2},{"replace",3},{"join",2},{"byte",2},{"chr",1},{"utf8",1},
    {"isutf8",1},{"zeros",1},{"pack",2},{"unpack",3},{"buffer",1},{"bytes",1},
    {"copybytes",5},{"fill",3},{"chars",1},{"fail",1},{"require",2},{"print",1},{"warn",1},
    {"read",1},{"write",2},{"exists",1},{"dir",1},{"mkdir",1},{"directory_entries",1},
    {"primitives",0},{"memory_info",0},{"del",2},{"floatbytes",1},
    {"spanbytes",4},{"countbyte",4},{"append",2},{"sliceat",3},{"pathpart",2}
};
V host_signatures(){
    V v(V::Map);for(auto& p:primitives)v.set(V(p.name),V(p.count));return v;
}
static i64 number(const string& s,int base){
    i64 n=0;
    need(base>=2&&base<=36,"integer base");
    auto [end,ec]=std::from_chars(s.data(),s.data()+s.size(),n,base);
    if(ec!=std::errc{}||end!=s.data()+s.size())error("bad integer: "+s.substr(0,64));
    return n;
}
static size_t length(i64 n){need(n>=0&&n<=i64(limit),"length range");return size_t(n);}
static const string& raw(const V& x){return x.t==V::Buffer?x.h->s:x.str();}
static void span(const string& s,size_t start,size_t n){need(start<=s.size()&&n<=s.size()-start,"byte range");}
static std::vector<string> filenames(const string& root){
    std::vector<string> out;need(!fs::is_symlink(path(root)),"symbolic link directory");
    for(const auto& x:fs::directory_iterator(path(root))){
        if(out.size()>=65536)error("too many files");
        out.push_back(u8(x.path().filename()));
    }
    return out;
}
// A read-only snapshot for measurement jobs. No process enumeration or
// memory limits are changed. No machine identifiers enter the result.
static V memory_info(){
    constexpr double gib=1073741824.0;
#ifdef _WIN32
    MEMORYSTATUSEX s{};s.dwLength=sizeof(s);
    if(!GlobalMemoryStatusEx(&s))return {};
    return object({V("avail_gb"),V(double(s.ullAvailPhys)/gib),
                   V("commit_free_gb"),V(double(s.ullAvailPageFile)/gib)});
#elif defined(__linux__)
    std::ifstream in("/proc/meminfo");
    std::string key;
    i64 available=-1,free_kb=-1,cap=-1,used=-1,kb=0;
    while(in>>key>>kb){
        if(key=="MemAvailable:")available=kb;
        else if(key=="MemFree:")free_kb=kb;
        else if(key=="CommitLimit:")cap=kb;
        else if(key=="Committed_AS:")used=kb;
        in.ignore(4096,'\n');
    }
    if(available<0)available=free_kb;
    if(available<0)return {};
    V commit;
    if(cap>=0&&used>=0)commit=V(double(cap-used)*1024/gib);
    return object({V("avail_gb"),V(double(available)*1024/gib),V("commit_free_gb"),commit});
#else
    return {};
#endif
}
V host(string_view name,Args args){return dispatch(name,{args.begin(),args.size()});}
V dispatch(string_view name,std::span<const V> args){
    if(name=="primitives")return host_signatures();
    if(name=="memory_info")return memory_info();
    const V& a=args.begin()[0];
    const V nil{};
    const V& b=args.size()>=2?args.begin()[1]:nil;
    const V& c=args.size()>=3?args.begin()[2]:nil;
    if(name=="size")return V(i64(a.size()));
    if(name=="kind")return V(a.kind());
    if(name=="text")return V(a.text());
    if(name=="number")return V(number(a.str(),10));
    if(name=="base")return V(number(a.str(),int(b.num())));
    if(name=="decimal"){
        const auto& s=a.str();double d=0;
        auto [end,ec]=std::from_chars(s.data(),s.data()+s.size(),d,std::chars_format::general);
        if(ec!=std::errc{}||end!=s.data()+s.size())error("invalid decimal");
        return V(d);
    }
    if(name=="has")return V(a.has(b));
    if(name=="get")return a.get(b,c);
    if(name=="put"){a.set(b,c);return {};}
    if(name=="keys"){V o(V::List);need(a.t==V::Map,"keys expects map");for(const auto& k:a.h->keys)o.push(V(k));return o;}
    if(name=="del"){
        need(a.t==V::Map,"del expects map");auto it=a.h->index.find(b.str());
        if(it==a.h->index.end())return V(false);
        auto j=it->second;a.h->index.erase(it);
        a.h->keys.erase(a.h->keys.begin()+j);a.h->values.erase(a.h->values.begin()+j);
        for(;j<a.size();++j)a.h->index[a.h->keys[j]]=j;
        return V(true);
    }
    if(name=="push"){a.push(b);return {};}
    if(name=="pop"){need(a.t==V::List&&a.size()>0,"pop expects non-empty list");auto v=a.h->values.back();a.h->values.pop_back();return v;}
    if(name=="spanbytes"){
        const auto& s=raw(a);
        auto i=pos(b.num(),s.size(),true);const auto& map=raw(c);
        if(map.size()!=256)error("byte set must contain 256 entries");
        bool match=args[3].truth();
        while(i<s.size()&&bool(map[(unsigned char)s[i]])==match)++i;
        return V(i64(i));
    }
    if(name=="countbyte"){
        const auto& s=raw(a);
        auto i=pos(b.num(),s.size(),true),j=pos(c.num(),s.size(),true);
        i64 value=args[3].num();
        need(i<=j&&value>=0&&value<=255,"byte counting range");
        return V(i64(std::count(s.begin()+i,s.begin()+j,char(value))));
    }
    if(name=="find"){
        auto at=a.str().find(b.str(),length(c.num()));return V(at==string::npos?i64(-1):i64(at));
    }
    if(name=="slice"||name=="sliceat"){
        auto lo=pos(b.num(),a.size(),true);
        auto hi=name=="slice"?pos(c.num(),a.size(),true):lo+length(c.num());
        need(hi>=lo&&hi<=a.size(),"bad slice");
        if(a.t==V::List){V v(V::List);v.h->values.assign(a.items().begin()+lo,a.items().begin()+hi);return v;}
        return V(raw(a).substr(lo,hi-lo));
    }
    if(name=="split"||name=="replace"){
        const auto& s=a.str();const auto& k=b.str();need(!k.empty(),"empty separator");
        V v(V::List);size_t p=0;string res;
        for(;;){
            auto q=s.find(k,p);
            if(name=="split")v.push(V(s.substr(p,q-p)));
            else{
                res.append(s,p,q-p);
                if(q!=string::npos)res+=c.str();
                need(res.size()<=limit,"replacement too large");
            }
            if(q==string::npos)break;
            p=q+k.size();
        }
        return name=="split"?v:V(std::move(res));
    }
    if(name=="join"){
        string s;bool first=true;
        for(auto& v:a.items()){
            if(!first)s+=b.str();
            first=false;s+=v.str();
            need(s.size()<=limit,"join too large");
        }
        return V(std::move(s));
    }
    if(name=="byte"){auto& s=raw(a);return V(int((unsigned char)s[pos(b.num(),s.size())]));}
    if(name=="chr")return V(codepoint(a.num()));
    if(name=="utf8"){utf8(a.str());return a;}
    if(name=="isutf8"){try{utf8(a.str());return V(true);}catch(const std::runtime_error&){return V(false);}}
    if(name=="chars"){utf8(a.str());i64 n=0;for(unsigned char x:a.str())n+=(x&192)!=128;return V(n);}
    if(name=="zeros")return V(string(length(a.num()),'\0'));
    if(name=="buffer"){V r(V::Buffer);r.h->s.resize(length(a.num()));return r;}
    if(name=="bytes")return V(raw(a));
    if(name=="append"){
        need(a.t==V::Buffer&&a.size()+b.size()<=limit,"buffer length");
        a.h->s+=raw(b);return {};
    }
    if(name=="copybytes"){
        need(a.t==V::Buffer,"copy destination");auto& src=raw(c);
        auto i=length(b.num()),j=length(args[3].num()),n=length(args[4].num());
        span(a.h->s,i,n);span(src,j,n);
        std::memmove(a.h->s.data()+i,src.data()+j,n);return {};
    }
    if(name=="fill"){
        need(a.t==V::Buffer,"fill destination");
        auto i=length(b.num()),n=length(c.num());span(a.h->s,i,n);
        std::memset(a.h->s.data()+i,0,n);return {};
    }
    if(name=="pack"||name=="floatbytes"){
        auto n=name=="pack"?length(b.num()):8;
        need(n>=1&&n<=8,"byte width");
        std::uint64_t val=name=="pack"?std::uint64_t(a.num()):std::bit_cast<std::uint64_t>(a.real());
        string s;for(size_t j=0;j<n;++j){s+=char(val&255);val>>=8;}return V(std::move(s));
    }
    if(name=="unpack"){
        auto& s=raw(a); auto i=length(b.num()),n=length(c.num());span(s,i,n);need(n>0&&n<=8,"byte width");
        std::uint64_t x=0;for(size_t j=n;j>0;--j)x=(x<<8)|(unsigned char)s[i+j-1];return V(i64(x));
    }
    if(name=="fail")reject(a.str());
    if(name=="require"){if(!a.truth())reject(b.str());return {};}
    if(name=="print"){std::cout<<a.text()<<'\n';return {};}
    if(name=="warn"){std::cerr<<a.text()<<'\n';return {};}
    if(name=="read")return V(read_file(a.str()));
    if(name=="write"){write_new(a.str(),raw(b));return {};}
    if(name=="exists")return V(fs::exists(path(a.str()))||fs::is_symlink(path(a.str())));
    if(name=="dir")return V(fs::is_directory(path(a.str()))&&!fs::is_symlink(path(a.str())));
    if(name=="mkdir"){need(fs::create_directory(path(a.str())),"output already exists: "+a.str());return {};}
    if(name=="directory_entries"){V v(V::List);for(const auto& s:filenames(a.str()))v.push(V(s));return v;}
    if(name=="pathpart"){
        auto p=path(a.str());
        // Inspect a stationary local tree without following the final link.
        // Junctions on Windows can otherwise appear to be normal directories.
        if(b.str()=="kind"){
#ifdef _WIN32
            const DWORD attrs=GetFileAttributesW(p.c_str());
            if(attrs==INVALID_FILE_ATTRIBUTES)return V("unknown");
            if(attrs&FILE_ATTRIBUTE_REPARSE_POINT)return V("link");
#endif
            std::error_code ec;
            auto t=fs::symlink_status(p,ec);
            if(ec)return V("unknown");
            if(fs::is_symlink(t))return V("link");
            if(fs::is_directory(t))return V("directory");
            if(fs::is_regular_file(t))return V("file");
            return V("unknown");
        }
        if(b.str()=="length"){
            std::error_code ec;
            auto n=fs::file_size(p,ec);
            return V(ec||n>uintmax_t(INT64_MAX)?i64(-1):i64(n));
        }
        if(b.str()=="name")return V(u8(p.filename()));
        if(b.str()=="parent")return V(u8(p.parent_path()));
        if(b.str()=="stem")return V(u8(p.stem()));
        if(b.str()=="absolute")return V(u8(fs::absolute(p).lexically_normal()));
    }
    error("unknown host primitive: "+string(name));
}

#ifdef BLED_VALUE_ABI
} // namespace bt
#else
static int start(const std::vector<string>& argv){
    try{
        V args(V::List);for(const auto& x:argv)args.push(V(x));
        V rc=b_main({args});
        return rc.t==V::Nil?0:int(rc.num());
    }catch(const std::exception& e){std::cerr<<"bledc: "<<e.what()<<'\n';return 2;}
}
} // namespace bt
#ifdef _WIN32
int wmain(int argc,wchar_t** argv){
    std::vector<std::string> args;
    _setmode(_fileno(stdout),_O_BINARY);_setmode(_fileno(stderr),_O_BINARY);
    for(int i=1;i<argc;++i)args.push_back(bt::u8(fs::path(argv[i])));
    return bt::start(args);
}
#else
int main(int argc,char** argv){
    return bt::start(std::vector<std::string>(argv+1,argv+argc));
}
#endif
#endif // BLED_VALUE_ABI
