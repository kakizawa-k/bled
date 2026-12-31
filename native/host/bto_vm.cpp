// Bled tool interpreter. Run trusted BTO programs only. They can read files
// and create new files through the same primitives as an AOT tool.
// There is deliberately no path from an HTTP operation to this entry point.
#include "host.hpp"
#include <algorithm>
#include <array>
#include <cstdint>
#include <set>
#include <utility>

namespace bt {
namespace {
using U=std::uint32_t;
using Vec=std::vector<V>;
struct Reader {
    const string& data;
    size_t cursor=0;
    string part(size_t count) {
        need(count<=data.size()-cursor,"truncated BTO1 payload");
        auto s=data.substr(cursor,count);cursor+=count;return s;
    }
    std::uint64_t bits(unsigned count){
        if(count>data.size()-cursor) error("truncated BTO1 field");
        std::uint64_t x=0;
        for(unsigned j=0;j<count;++j)x|=std::uint64_t((unsigned char)data[cursor++])<<(j*8);
        return x;
    }
    U field(unsigned count=4){return U(bits(count));}
};
enum Op:U {Const,Load,Store,Drop,Array,Map,At,Binary,Unary,Call,Host,Return,Jump,
           WhenFalse,And,Or,Bool,Snapshot,Next,Attempt};
struct Ins { U op,arg,pop=0,push=0; };
struct Function {
    string name;
    U argc=0,locals=0,stack=0;
    std::vector<Ins> code;
};
bool name_ok(const string& s){
    if(s.empty()||s.size()>=192)return false;
    for(size_t i=0;i<s.size();++i){
        char x=s[i];
        if(!((x>='a'&&x<='z')||(x>='A'&&x<='Z')||x=='_'||(i&&x>='0'&&x<='9')))return false;
    }
    return true;
}
struct Image {
    const V prim=host_signatures();
    Vec constants={V(),V(false),V(true)};
    std::vector<Function> funcs;
    U entry=0;
    std::uint64_t fuel=3000000000ULL;
    const string& symbol(U id)const{
        if(id>=constants.size())error("BTO1 name index");
        return constants[id].str();
    }
    explicit Image(const string& data) {
        Reader r{data};
        need(r.part(4)=="BTO1","expected a BTO1 tool image");
        U pool=r.field(),n=r.field();entry=r.field();
        need(pool>=3&&pool<=262144&&n>=1&&n<=8192&&entry<n,"BTO1 header bounds");
        constants.reserve(pool);funcs.reserve(n);
        for(U j=3;j<pool;++j){
            auto tag=r.field(1);
            if(tag=='i')constants.emplace_back(i64(r.bits(8)));
            else if(tag=='s'){
                auto len=r.field();need(len<=3499,"BTO1 constant too long");
                auto value=r.part(len);utf8(value);constants.emplace_back(std::move(value));
            }else error("BTO1 literal tag");
        }
        std::set<string> names;
        size_t total=0;
        for(U j=0;j<n;++j){
            Function f;f.name=symbol(r.field());
            need(name_ok(f.name)&&!prim.has(V(f.name))&&names.insert(f.name).second,"BTO1 function name");
            f.argc=r.field(2);f.locals=r.field(2);
            need(f.argc<=128&&f.locals>=f.argc&&f.locals<=4096,"BTO1 local count");
            U count=r.field();total+=count;
            need(count>=1&&total<=1048576,"BTO1 instruction count");
            f.code.reserve(count);
            for(U k=0;k<count;++k)f.code.push_back({r.field(1),r.field()});
            funcs.push_back(std::move(f));
        }
        need(r.cursor==data.size(),"BTO1 trailing data");
        need(funcs[entry].name=="main"&&funcs[entry].argc==1,"BTO1 entry point");
        for(auto& f:funcs)verify(f);
    }
    void verify(Function& f){
        const static std::set<string> ops={"+","-","*","/","%","|","&","^","<<",">>","==","!=","<",">","<=",">="};
        for(auto& i:f.code){
            U x=i.arg;
            if(i.op==Load||i.op==Store)need(x<f.locals,"BTO1 local index");
            if(i.op==Snapshot||i.op==Next)need(f.locals>=3&&x<f.locals-2,"BTO1 iterator local");
            if(i.op>=Jump&&i.op<=Or)need(x<f.code.size(),"BTO1 branch target");
            if(i.op==Drop||i.op==At||i.op==Return||i.op==Bool)need(!x,"BTO1 reserved operand");
            switch(i.op){
            case Const:need(x<constants.size(),"BTO1 constant index");i.push=1;break;
            case Next:case Load:i.push=1;break;
            case Store:case Drop:case Snapshot:case Return:case WhenFalse:case And:case Or:i.pop=1;break;
            case Array:case Map:
                need(x<=4096&&(i.op==Array||x%2==0),"BTO1 collection size");i.pop=x;i.push=1;break;
            case Binary:need(ops.count(symbol(x))==1,"BTO1 binary operator");i.pop=2;i.push=1;break;
            case At:i.pop=2;i.push=1;break;
            case Unary:{
                auto& s=symbol(x);need(s=="!"||s=="~"||s=="-","BTO1 unary operator");
                i.pop=1;i.push=1;break;}
            case Bool:i.pop=1;i.push=1;break;
            case Attempt:case Call:need(x<funcs.size(),"BTO1 function index");i.pop=funcs[x].argc;i.push=1;break;
            case Host:
                need(x<constants.size()&&prim.has(constants[x]),"BTO1 primitive index");
                i.pop=U(prim.at(constants[x]).num());i.push=1;break;
            case Jump:break;
            default:error("unknown BTO1 opcode");
            }
        }
        std::vector<int> heights(f.code.size(),-1);
        std::vector<U> work;
        auto visit=[&](U pc,U height){
            if(pc>=heights.size())error("BTO1 falls off end of function");
            if(height>8192)error("BTO1 operand stack limit");
            if(heights[pc]<0){heights[pc]=int(height);work.push_back(pc);}
            else if(heights[pc]!=int(height))error("BTO1 inconsistent branch heights");
            f.stack=std::max(f.stack,height);
        };
        visit(0,0);
        while(!work.empty()){
            U p=work.back();work.pop_back();auto& i=f.code[p];
            U h=U(heights[p]);if(h<i.pop)error("BTO1 operand stack underflow");
            h=h-i.pop+i.push;
            if(i.op==Return){need(h==0,"BTO1 return stack");continue;}
            if(i.op==Jump){visit(i.arg,h);continue;}
            if(i.op==WhenFalse)visit(i.arg,h);
            if(i.op==And||i.op==Or)visit(i.arg,h+1);
            visit(p+1,h);
        }
    }
    V call(U id,std::span<const V> args){
        const auto& f=funcs[id];
        Frame frame(f.name.c_str());
        Vec slots(f.locals);std::copy(args.begin(),args.end(),slots.begin());
        Vec stack;stack.reserve(f.stack);
        U pc=0;
        for(;;){
            if(!fuel)error("BTO1 tool instruction limit");
            --fuel;
            const auto& ins=f.code[pc++];
            const U x=ins.arg;
            auto base=stack.size()-ins.pop;
            V v;
            switch(ins.op){
            case Const:v=constants[x];break;
            case Load:v=slots[x];break;
            case Store:slots[x]=stack.back();break;
            case Drop:break;
            case Array:
                v=V(V::List);for(auto j=base;j<stack.size();++j)v.push(stack[j]);break;
            case Map:
                v=V(V::Map);
                for(auto j=base;j<stack.size();j+=2){
                    if(v.has(stack[j]))error("duplicate key: "+stack[j].str());
                    v.set(stack[j],stack[j+1]);
                }
                break;
            case At:v=stack[base].at(stack[base+1]);break;
            case Binary:v=binary(constants[x].str(),{stack[base],stack[base+1]});break;
            case Unary:v=unary(constants[x].str(),stack[base]);break;
            case Attempt:
                try{v=accepted(call(x,std::span<const V>(stack).subspan(base)));}
                catch(const Rejected& e){v=rejected(e);}
                break;
            case Call:v=call(x,std::span<const V>(stack).subspan(base));break;
            case Host:v=dispatch(constants[x].str(),std::span<const V>(stack).subspan(base));break;
            case Return:return stack.back();
            case Jump:pc=x;continue;
            case WhenFalse:if(!stack.back().truth())pc=x;break;
            case And:case Or:{
                bool t=stack.back().truth();
                if(t==(ins.op==Or)){pc=x;stack.back()=V(t);continue;}
                break;}
            case Bool:v=V(stack.back().truth());break;
            case Snapshot:{
                V xs(V::List);for(const V& element:stack.back().items())xs.push(element);
                slots[x]=std::move(xs);slots[x+1]=V(0);break;}
            case Next:{
                const auto& xs=slots[x].items();
                auto idx=slots[x+1].num();
                if(idx<0||size_t(idx)>xs.size())error("BTO1 iterator index");
                bool more=size_t(idx)<xs.size();
                if(more){slots[x+2]=xs[size_t(idx)];slots[x+1]=V(idx+1);}
                v=V(more);break;}
            default:error("unhandled BTO1 instruction");
            }
            stack.resize(base);
            if(ins.push)stack.push_back(std::move(v));
        }
    }
};
} // namespace
V b_main(Args args){
    const V input=arg(args,0);
    const auto& argv=input.items();
    if(argv.empty()||argv[0].str()=="--help"){
        host("print",{V("bledvm [--check] TRUSTED_TOOL.bto [tool arguments]\nPrograms have file access. Run trusted Bled tools only.")});
        return V(0);
    }
    bool check=argv[0].str()=="--check";
    if(check)need(argv.size()==2,"bledvm --check TOOL.bto");
    Image code(read_file(argv[check?1:0].str()));
    if(check){
        host("print",{V("BTO1 checked: "+std::to_string(code.funcs.size())+" functions, "+
                        std::to_string(code.constants.size())+" constants")});
        return V(0);
    }
    V user(V::List);
    for(size_t i=1;i<argv.size();++i)user.push(argv[i]);
    return code.call(code.entry,std::span<const V>(&user,1));
}
} // namespace bt