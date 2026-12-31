// Minimal stage 0 for the Bled tools language. Only needed to rebuild stage 1.
// Emits C++ for the compiler itself. It cannot compile contracts or assemble BLEX.
#include "host.hpp"
#include <map>
#include <set>
#include <cctype>
#include <charconv>
#include <sstream>

namespace bt {
static string quote_cpp(const string& s){
    string out="\"";
    for(unsigned char c:s){
        if(c=='"'||c=='\\'){out+='\\';out+=char(c);}
        else if(c>=32&&c<127)out+=char(c);
        else{out+='\\';out+=char('0'+(c>>6));out+=char('0'+((c>>3)&7));out+=char('0'+(c&7));}
    }
    return out+"\"";
}
class Seed{
    std::vector<string> ts;
    size_t i=0;
    string pre,body;
    const V intr=host_signatures();
    int depth=0;
    string peek(size_t n=0){return i+n<ts.size()?ts[i+n]:"";}
    string take(){need(i<ts.size(),"seed: unexpected end");return ts[i++];}
    bool eat(string_view s){if(peek()!=s)return false;++i;return true;}
    void expect(string s){if(!eat(s))error("seed: expected "+s+", got "+peek()+" after token "+std::to_string(i));}
    static bool alpha(char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='_';}
    static bool digit(char c){return c>='0'&&c<='9';}
    string ident(){string s=take();need(alpha(s[0]),"seed: bad name "+s);return s;}
    void lex(const string& s){
        utf8(s);
        for(size_t j=0;j<s.size();){
            char c=s[j++];
            if(c==' '||c=='\n'||c=='\r'||c=='\t')continue;
            if(c=='/'&&j<s.size()&&s[j]=='/'){while(j<s.size()&&s[j]!='\n')++j;continue;}
            if(c=='"'){
                string t="\"";
                while(j<s.size()&&s[j]!='"'){
                    char ch=s[j++];
                    if(ch=='\\'){
                        need(j<s.size(),"seed: bad escape");char e=s[j++];
                        switch(e){case 'n':ch='\n';break;case 't':ch='\t';break;case 'r':ch='\r';break;case '0':ch=0;break;
                        case '\\':case '"':ch=e;break;default:error("seed: bad string escape");}
                    }
                    t+=ch;
                }
                need(j<s.size(),"seed: unclosed string");++j;ts.push_back(t);continue;
            }
            size_t lo=j-1;
            if(alpha(c)){while(j<s.size()&&(alpha(s[j])||digit(s[j])))++j;}
            else if(digit(c)){while(j<s.size()&&digit(s[j]))++j;}
            else if(j<s.size()){
                static const std::set<string> pairs={"==","!=","<=",">=","&&","||","<<",">>"};
                if(pairs.count(s.substr(lo,2)))++j;
            }
            ts.push_back(s.substr(lo,j-lo));
        }
    }
    string join_args(string close,bool map=false){
        string s;
        if(eat(close))return s;
        do{
            if(!s.empty())s+=",";
            s+=expr();
            if(map){expect(":");s+=","+expr();}
        }while(eat(",")&&peek()!=close);
        expect(close);
        return s;
    }
    string atom(){
        if(eat("(")){string v=expr();expect(")");return v;}
        if(eat("["))return "list({"+join_args("]")+"})";
        if(eat("{"))return "object({"+join_args("}",true)+"})";
        if(peek()=="!"||peek()=="-"||peek()=="~"){
            string op=take();return "unary("+quote_cpp(op)+","+expr(11)+")";
        }
        if(eat("null"))return "V()";
        if(eat("true"))return "V(true)";
        if(eat("false"))return "V(false)";
        if(!peek().empty()&&peek()[0]=='"')return "lit("+quote_cpp(take().substr(1))+")";
        if(!peek().empty()&&digit(peek()[0]))return "V(i64("+std::to_string(std::stoll(take()))+"LL))";
        string id=ident();
        if(!eat("("))return "v_"+id;
        string params=join_args(")");
        if(intr.has(V(id)))return "host("+quote_cpp(id)+",{"+params+"})";
        return "b_"+id+"({"+params+"})";
    }
    string expr(int minimum=1){
        if(++depth>128)error("seed: expression too deep");
        static const std::map<string,int> prec={{"||",1},{"&&",2},{"|",3},{"^",4},{"&",5},{"==",6},{"!=",6},
            {"<",7},{">",7},{"<=",7},{">=",7},{"<<",8},{">>",8},{"+",9},{"-",9},{"*",10},{"/",10},{"%",10}};
        string s=atom();
        while(eat("[")){string key=expr();expect("]");s="("+s+").at("+key+")";}
        for(;;){
            auto it=prec.find(peek());
            if(it==prec.end()||it->second<minimum)break;
            string op=take();auto b=expr(it->second+1);
            if(op=="&&"||op=="||")s="V(("+s+").truth()"+op+"("+b+").truth())";
            else s="binary("+quote_cpp(op)+",{"+s+","+b+"})";
        }
        --depth;return s;
    }
    void block(){
        expect("{");body+="{\n";
        while(!eat("}"))stmt();
        body+="}\n";
    }
    void stmt(){
        if(eat("if")){
            body+="if(("+expr()+").truth())";block();
            if(eat("else")){body+="else ";if(peek()=="if")stmt();else block();}
            return;
        }
        if(eat("while")){body+="while(("+expr()+").truth())";block();return;}
        if(eat("for")){
            string name=ident();expect("in");string xs=expr();
            body+="for(V v_"+name+":std::vector<V>(("+xs+").items()))";block();return;
        }
        if(eat("let")){string n=ident();expect("=");body+="V v_"+n+"="+expr()+";\n";}
        else if(eat("return")){body+="return "+(peek()==";"?string("V()"):expr())+";\n";}
        else if(peek()=="continue"||peek()=="break")body+=take()+";\n";
        else if(peek(1)=="="){string n=ident();expect("=");body+="v_"+n+"="+expr()+";\n";}
        else body+=expr()+";\n";
        expect(";");
    }
public:
    void source(const string& src){
        lex(src);
        while(i<ts.size()){
            expect("fn");auto name=ident();expect("(");
            pre+="V b_"+name+"(Args);\n";
            body+="V b_"+name+"(Args a){\nFrame frame("+quote_cpp(name)+");\n";
            size_t k=0;
            if(!eat(")")){
                do{string p=ident();body+="V v_"+p+"=arg(a,"+std::to_string(k++)+");\n";}while(eat(","));
                expect(")");
            }
            block();body+="return V();\n}\n";
        }
    }
    string finish(){return "#include \"host.hpp\"\nnamespace bt {\n"+pre+body+"}\n";}
};
V b_main(Args args){
    auto xs=arg(args,0).items();need(xs.size()>=4&&xs[0].str()=="tool"&&xs[xs.size()-2].str()=="--out","seed tool SOURCE... --out FILE");
    Seed s;
    for(size_t j=1;j<xs.size()-2;++j)s.source(read_file(xs[j].str()));
    write_new(xs.back().str(),s.finish());return V(0);
}
} // namespace bt
