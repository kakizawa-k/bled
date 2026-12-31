/* Generated from Bled word functions. */
static W wc[145];
static void w_init_literals(void){
wc[0]=w_imm("direct: missing call frame",26);
wc[1]=w_imm("direct: operand stack underflow",31);
wc[2]=w_imm("direct: variable outside frame",30);
wc[3]=w_imm("direct: stack limit",19);
wc[4]=w_imm("direct: result range",20);
wc[5]=w_imm("direct: literal outside table",29);
wc[6]=w_imm(" <- ",4);
wc[7]=w_imm("\012  at ",6);
wc[8]=w_imm("pending rejection",17);
wc[9]=w_imm("direct: tool instruction limit",30);
wc[10]=w_imm("direct: short literal",21);
wc[11]=w_imm("direct: invalid pool shape",26);
wc[12]=w_imm("direct: unexpected literal tag",30);
wc[13]=w_imm("direct: invalid string length",29);
wc[14]=w_imm("direct: trailing literal data",29);
wc[15]=w_imm("direct: runtime version or initialization",41);
wc[16]=w_imm("bledc: ",7);
wc[17]=w_imm("\012",1);
wc[18]=w_imm("direct: missing result",22);
wc[19]=w_imm("call depth exceeded",19);
wc[20]=w_imm("direct: variable count",22);
wc[21]=w_imm("direct: result count",20);
wc[22]=w_imm("ok",2);
wc[23]=w_imm("error",5);
wc[24]=w_imm("value",5);
wc[25]=w_imm("direct: odd map length",22);
wc[26]=w_imm("invalid host call",17);
wc[27]=w_imm("direct: invalid iterator index",30);
wc[28]=w_imm("decimal limb limit",18);
wc[29]=w_imm("non-finite decimal",18);
wc[30]=w_imm("decimal rounding interval",25);
wc[31]=w_imm("index ",6);
wc[32]=w_imm(" out of range ",14);
wc[33]=w_imm("invalid file name",17);
wc[34]=w_imm("/",1);
wc[35]=w_imm(".",1);
wc[36]=w_imm("..",2);
wc[37]=w_imm("kind",4);
wc[38]=w_imm("file",4);
wc[39]=w_imm("directory",9);
wc[40]=w_imm("link",4);
wc[41]=w_imm("unknown",7);
wc[42]=w_imm("length",6);
wc[43]=w_imm("absolute",8);
wc[44]=w_imm("parent",6);
wc[45]=w_imm("name",4);
wc[46]=w_imm("stem",4);
wc[47]=w_imm("invalid path operation",22);
wc[48]=w_imm("directory name length",21);
wc[49]=w_imm("expected regular file: ",23);
wc[50]=w_imm("avail_gb",8);
wc[51]=w_imm("commit_free_gb",14);
wc[52]=w_imm("duplicate key: ",15);
wc[53]=w_imm("map too large",13);
wc[54]=w_imm("comparison exceeds depth limit",30);
wc[55]=w_imm("missing key: ",13);
wc[56]=w_imm("cannot index value",18);
wc[57]=w_imm("cannot assign to value",22);
wc[58]=w_imm("integer overflow",16);
wc[59]=w_imm("division by zero",16);
wc[60]=w_imm("shift range",11);
wc[61]=w_imm("bad integer operator",20);
wc[62]=w_imm("integer base",12);
wc[63]=w_imm("bad integer",11);
wc[64]=w_imm("invalid decimal",15);
wc[65]=w_imm("decimal exponent",16);
wc[66]=w_imm("null",4);
wc[67]=w_imm("bool",4);
wc[68]=w_imm("int",3);
wc[69]=w_imm("float",5);
wc[70]=w_imm("str",3);
wc[71]=w_imm("list",4);
wc[72]=w_imm("map",3);
wc[73]=w_imm("buffer",6);
wc[74]=w_imm("false",5);
wc[75]=w_imm("true",4);
wc[76]=w_imm("expected scalar",15);
wc[77]=w_imm("size",4);
wc[78]=w_imm("text",4);
wc[79]=w_imm("number",6);
wc[80]=w_imm("decimal",7);
wc[81]=w_imm("base",4);
wc[82]=w_imm("has",3);
wc[83]=w_imm("get",3);
wc[84]=w_imm("put",3);
wc[85]=w_imm("keys",4);
wc[86]=w_imm("push",4);
wc[87]=w_imm("pop",3);
wc[88]=w_imm("slice",5);
wc[89]=w_imm("find",4);
wc[90]=w_imm("split",5);
wc[91]=w_imm("replace",7);
wc[92]=w_imm("join",4);
wc[93]=w_imm("byte",4);
wc[94]=w_imm("chr",3);
wc[95]=w_imm("utf8",4);
wc[96]=w_imm("isutf8",6);
wc[97]=w_imm("zeros",5);
wc[98]=w_imm("pack",4);
wc[99]=w_imm("unpack",6);
wc[100]=w_imm("bytes",5);
wc[101]=w_imm("copybytes",9);
wc[102]=w_imm("fill",4);
wc[103]=w_imm("chars",5);
wc[104]=w_imm("fail",4);
wc[105]=w_imm("require",7);
wc[106]=w_imm("print",5);
wc[107]=w_imm("warn",4);
wc[108]=w_imm("read",4);
wc[109]=w_imm("write",5);
wc[110]=w_imm("exists",6);
wc[111]=w_imm("dir",3);
wc[112]=w_imm("mkdir",5);
wc[113]=w_imm("directory_entries",17);
wc[114]=w_imm("primitives",10);
wc[115]=w_imm("memory_info",11);
wc[116]=w_imm("del",3);
wc[117]=w_imm("floatbytes",10);
wc[118]=w_imm("spanbytes",9);
wc[119]=w_imm("countbyte",9);
wc[120]=w_imm("append",6);
wc[121]=w_imm("sliceat",7);
wc[122]=w_imm("pathpart",8);
wc[123]=w_imm("invalid primitive index or arity",32);
wc[124]=w_imm("unknown host primitive",22);
wc[125]=w_imm("unexpected value kind",21);
wc[126]=w_imm("expected integer, got ",22);
wc[127]=w_imm("value has no length",19);
wc[128]=w_imm("byte limit",10);
wc[129]=w_imm("list too large",14);
wc[130]=w_imm("pop expects non-empty list",26);
wc[131]=w_imm("expected string or buffer",25);
wc[132]=w_imm("invalid UTF-8",13);
wc[133]=w_imm("invalid codepoint",17);
wc[134]=w_imm("bad slice",9);
wc[135]=w_imm("empty separator",15);
wc[136]=w_imm("byte set must contain 256 entries",33);
wc[137]=w_imm("byte counting range",19);
wc[138]=w_imm("byte range",10);
wc[139]=w_imm("byte width",10);
wc[140]=w_imm("invalid unary operation",23);
wc[141]=w_imm("invalid binary operator",23);
wc[142]=w_imm("operator length",15);
wc[143]=w_imm("invalid float operation",23);
}
static W w_fn_vt_stack(void);
static W w_fn_vt_frame(void);
static W w_fn_vt_floor(void);
static W w_fn_vt_first(W v0);
static W w_fn_vt_slot(W v0);
static W w_fn_vt_room(W v0);
static W w_fn_vt_push(W v0);
static W w_fn_vt_take(void);
static W w_fn_vt_erase(W v0);
static W w_fn_vt_set(W v0,W v1);
static W w_fn_vt_result(W v0,W v1);
static W w_fn_vt_constant(W v0);
static W w_fn_vt_clear_frame(void);
static W w_fn_vt_trace(void);
static W w_fn_vt_reject(W v0);
static W w_fn_vt_tick(void);
static W w_fn_vt_field(W v0,W v1,W v2);
static W w_fn_vt_constants(W v0,W v1);
static W w_fn_main(W v0);
static W w_fn_api_Begin(W v0,W v1,W v2);
static W w_fn_api_End(void);
static W w_fn_api_Enter(W v0,W v1,W v2);
static W w_fn_api_Abort(void);
static W w_fn_api_Return(void);
static W w_fn_api_Attempt(void);
static W w_fn_api_Tick(void);
static W w_fn_api_Const(W v0);
static W w_fn_api_Load(W v0);
static W w_fn_api_Store(W v0);
static W w_fn_api_Drop(void);
static W w_fn_api_Array(W v0);
static W w_fn_api_Map(W v0);
static W w_fn_vi_pair(W v0,W v1,W v2);
static W w_fn_vt_pair(W v0,W v1,W v2,W v3,W v4);
static W w_fn_api_At(void);
static W w_fn_api_Binary(W v0);
static W w_fn_api_Unary(W v0);
static W w_fn_api_Host(W v0,W v1);
static W w_fn_api_False(void);
static W w_fn_vt_shortcut(W v0);
static W w_fn_api_And(void);
static W w_fn_api_Or(void);
static W w_fn_api_Bool(void);
static W w_fn_api_Snapshot(W v0);
static W w_fn_api_Next(W v0);
static W w_fn_vb_pair32(W v0,W v1,W v2);
static W w_fn_vb_tv_window(void);
static W w_fn_vb_leaf(W v0,W v1,W v2,W v3);
static W w_fn_vb_walk(W v0,W v1,W v2,W v3,W v4,W v5,W v6);
static W w_fn_vfp_new(W v0);
static W w_fn_vfp_scale(W v0,W v1,W v2,W v3);
static W w_fn_vfp_power(W v0,W v1,W v2);
static W w_fn_vfp_bits(W v0);
static W w_fn_vfp_order(W v0,W v1);
static W w_fn_vfp_sub(W v0,W v1);
static W w_fn_vfp_round(W v0,W v1,W v2);
static W w_fn_vfp_read_inner(W v0,W v1,W v2,W v3);
static W w_fn_vfp_read(W v0,W v1,W v2);
static W w_fn_vfp_pow10(W v0);
static W w_fn_vfp_product(W v0,W v1);
static W w_fn_vfp_places(W v0);
static W w_fn_vfp_head(W v0,W v1);
static W w_fn_vfp_side(W v0,W v1,W v2);
static W w_fn_vfp_write_number(W v0,W v1,W v2,W v3);
static W w_fn_vfp_scientific(W v0,W v1,W v2,W v3);
static W w_fn_vfp_digits(W v0);
static W w_fn_vd_part(W v0);
static W w_fn_vd_open(void);
static W w_fn_vd_finish(void);
static W w_fn_vd_literal(W v0);
static W w_fn_vd_index(W v0,W v1);
static W w_fn_vd_data(W v0,W v1,W v2);
static W w_fn_vd_kind(W v0,W v1);
static W w_fn_vf_unpack(W v0);
static W w_fn_vf_windows(void);
static W w_fn_vf_name(W v0);
static W w_fn_vf_sep(W v0,W v1);
static W w_fn_vf_root(W v0,W v1,W v2);
static W w_fn_vf_absolute(W v0,W v1);
static W w_fn_vf_part(W v0,W v1);
static W w_fn_vf_entries(W v0);
static W w_fn_vf_read(W v0);
static W w_fn_vf_memory(void);
static W w_fn_v_map(void);
static W w_fn_vm_key(W v0);
static W w_fn_vm_same(W v0,W v1);
static W w_fn_vm_seek(W v0,W v1,W v2);
static W w_fn_vm_index(W v0,W v1);
static W w_fn_vm_rebuild(W v0,W v1);
static W w_fn_vm_set(W v0,W v1,W v2,W v3);
static W w_fn_vm_del(W v0,W v1);
static W w_fn_vm_keys(W v0);
static W w_fn_vm_field(W v0,W v1,W v2);
static W w_fn_v_eq(W v0,W v1,W v2);
static W w_fn_v_at(W v0,W v1,W v2,W v3);
static W w_fn_v_set(W v0,W v1,W v2);
static W w_fn_vn_min(void);
static W w_fn_vn_max(void);
static W w_fn_vn_overflow(void);
static W w_fn_vn_checked(W v0,W v1,W v2);
static W w_fn_vn_read4(W v0,W v1,W v2);
static W w_fn_vn_non_dec4(W v0);
static W w_fn_vn_dec4(W v0);
static W w_fn_vn_non_hex4(W v0);
static W w_fn_vn_hex4(W v0);
static W w_fn_vn_bcd4(W v0);
static W w_fn_vn_ascii4(W v0);
static W w_fn_vn_parse(W v0,W v1);
static W w_fn_vn_text(W v0);
static W w_fn_vn_real(W v0);
static W w_fn_vn_bits(W v0);
static W w_fn_vn_decimal(W v0);
static W w_fn_vn_format(W v0);
static W w_fn_vn_kind(W v0);
static W w_fn_vn_scalar(W v0);
static W w_fn_vh_primitives(void);
static W w_fn_vh_bind(W v0,W v1);
static W w_fn_vh_call(W v0,W v1,W v2,W v3,W v4,W v5);
static W w_fn_vb_rotate(W v0,W v1);
static W w_fn_vb_be32(W v0,W v1,W v2);
static W w_fn_vb_constants(W v0,W v1);
static W w_fn_vb_sum(W v0,W v1,W v2);
static W w_fn_vb_block(W v0,W v1,W v2,W v3,W v4);
static W w_fn_vb_sha256(void);
static W w_fn_vb_table(W v0,W v1);
static W w_fn_vb_zip_crc(void);
static W w_fn_v_tag(W v0);
static W w_fn_v_heap(W v0);
static W w_fn_v_must(W v0,W v1);
static W w_fn_v_new(W v0,W v1,W v2,W v3);
static W w_fn_v_check(W v0,W v1);
static W w_fn_v_share(W v0);
static W w_fn_v_defer(W v0,W v1);
static W w_fn_v_drop(W v0);
static W w_fn_v_int(W v0);
static W w_fn_v_number(W v0);
static W w_fn_v_bool(W v0);
static W w_fn_v_truth(W v0);
static W w_fn_v_size(W v0);
static W w_fn_v_offset(W v0,W v1,W v2);
static W w_fn_v_limit(W v0);
static W w_fn_v_room(W v0,W v1);
static W w_fn_v_list(void);
static W w_fn_v_reserve(W v0);
static W w_fn_v_take(W v0,W v1);
static W w_fn_v_add(W v0,W v1);
static W w_fn_v_item(W v0,W v1);
static W w_fn_v_set_item(W v0,W v1,W v2);
static W w_fn_v_pop(W v0);
static W w_fn_v_seq(W v0,W v1,W v2);
static W w_fn_v_raw(W v0);
static W w_fn_v_string(W v0);
static W w_fn_v_block(W v0,W v1);
static W w_fn_v_copy(W v0,W v1,W v2,W v3);
static W w_fn_v_literal(W v0);
static W w_fn_v_const_bytes(W v0,W v1);
static W w_fn_v_byte(W v0,W v1);
static W w_fn_v_store(W v0,W v1,W v2);
static W w_fn_v_cat(W v0,W v1);
static W w_fn_v_append_bytes(W v0,W v1,W v2,W v3);
static W w_fn_v_append_byte(W v0,W v1);
static W w_fn_v_text_order(W v0,W v1);
static W w_fn_vs_count(W v0);
static W w_fn_vs_valid(W v0);
static W w_fn_vs_point(W v0);
static W w_fn_vs_slice(W v0,W v1,W v2,W v3);
static W w_fn_vs_find(W v0,W v1,W v2);
static W w_fn_vs_has(W v0,W v1);
static W w_fn_vs_split(W v0,W v1,W v2,W v3);
static W w_fn_vs_join(W v0,W v1);
static W w_fn_vs_span(W v0,W v1,W v2,W v3);
static W w_fn_vs_tally(W v0,W v1,W v2,W v3);
static W w_fn_vs_bound(W v0,W v1,W v2);
static W w_fn_vs_move(W v0,W v1,W v2,W v3,W v4);
static W w_fn_vs_pack(W v0,W v1);
static W w_fn_vs_unpack(W v0,W v1,W v2);
static W w_fn_vs_emit(W v0,W v1);
static W w_fn_vs_log(W v0,W v1);
static W w_fn_vo_less(W v0,W v1);
static W w_fn_vo_unary(W v0,W v1);
static W w_fn_vo_binary(W v0,W v1,W v2);
static W w_fn_vt_stack(void){
W t0=sys_state(UINT64_C(2));
return (t0);
return 0;
}
static W w_fn_vt_frame(void){
W t0=sys_state(UINT64_C(1));
W v0=t0;
W t1=w_fn_v_must(((W)(wi(v0)>wi(UINT64_C(0)))),wc[0]);
(void)(t1);
return (((W)(UINT64_C(3)*((W)(v0-UINT64_C(1))))));
return 0;
}
static W w_fn_vt_floor(void){
W t0=sys_state(UINT64_C(1));
W v0=t0;
if(((W)(!v0))){
return (UINT64_C(0));
}
W t1=sys_state(UINT64_C(4));
W t2=sys_get(t1,((W)(((W)(UINT64_C(3)*v0))-UINT64_C(1))));
return (t2);
return 0;
}
static W w_fn_vt_first(W v0){
W t0=sys_state(UINT64_C(3));
W v1=((W)(t0-v0));
W t1=w_fn_vt_floor();
if(((W)(wi(v1)<wi(t1)))){
W t2=w_fn_vd_literal(wc[1]);
(void)(t2);
}
return (v1);
return 0;
}
static W w_fn_vt_slot(W v0){
W t0=sys_state(UINT64_C(1));
W v1=t0;
if(((W)(wi(v1)<=wi(UINT64_C(0))))){
W t1=w_fn_vd_literal(wc[0]);
(void)(t1);
}
W t2=sys_state(UINT64_C(4));
W v2=t2;
W t3=sys_get(v2,((W)(((W)(v1*UINT64_C(3)))-UINT64_C(2))));
W v3=t3;
W t4=sys_get(v2,((W)(((W)(v1*UINT64_C(3)))-UINT64_C(1))));
W v4=t4;
W t5=!!(((W)(wi(v0)<wi(UINT64_C(0))))); if(!t5){
t5=!!(((W)(wi(v0)>=wi(((W)(v4-v3))))));
}
if(t5){
W t6=w_fn_vd_literal(wc[2]);
(void)(t6);
}
return (((W)(v3+v0)));
return 0;
}
static W w_fn_vt_room(W v0){
W t0=w_fn_vt_stack();
W v1=t0;
W t1=sys_len(v1);
W v2=ws(t1,UINT64_C(3),1);
if(((W)(wi(v0)>wi(v2)))){
W t2=w_fn_v_must(((W)(wi(v0)<=wi(UINT64_C(4194304)))),wc[3]);
(void)(t2);
for(;;){
if(!(((W)(wi(v2)<wi(v0)))))break;
v2=((W)(v2*UINT64_C(2)));
}
W t3=sys_resize(v1,((W)(v2*UINT64_C(8))));
(void)(t3);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_push(W v0){
W t0=sys_state(UINT64_C(3));
W v1=t0;
W t1=w_fn_vt_stack();
W v2=t1;
W t2=sys_len(v2);
if(((W)(wi(v1)>=wi(ws(t2,UINT64_C(3),1))))){
W t3=w_fn_vt_room(((W)(v1+UINT64_C(1))));
(void)(t3);
}
W t4=sys_put(v2,v1,v0);
(void)(t4);
W t5=sys_set(UINT64_C(3),((W)(v1+UINT64_C(1))));
(void)(t5);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_take(void){
W t0=w_fn_vt_first(UINT64_C(1));
W v0=t0;
W t1=w_fn_vt_stack();
W t2=sys_get(t1,v0);
W v1=t2;
W t3=sys_set(UINT64_C(3),v0);
(void)(t3);
return (v1);
return 0;
}
static W w_fn_vt_erase(W v0){
W t0=sys_state(UINT64_C(3));
W v1=t0;
W t1=w_fn_vt_stack();
W v2=t1;
for(;;){
if(!(((W)(wi(v1)>wi(v0)))))break;
v1=((W)(v1-UINT64_C(1)));
W t2=sys_get(v2,v1);
W t3=w_fn_v_drop(t2);
(void)(t3);
}
W t4=sys_set(UINT64_C(3),v0);
(void)(t4);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_set(W v0,W v1){
W t0=w_fn_vt_stack();
W v2=t0;
W t1=sys_get(v2,v0);
W v3=t1;
W t2=sys_put(v2,v0,v1);
(void)(t2);
W t3=w_fn_v_drop(v3);
(void)(t3);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_result(W v0,W v1){
W t0=sys_state(UINT64_C(3));
W v2=t0;
if(((W)(v2==v0))){
W t1=w_fn_vt_push(v1);
return (t1);
}
W t2=!!(((W)(wi(v0)>=wi(UINT64_C(0))))); if(t2){
t2=!!(((W)(wi(v0)<wi(v2))));
}
W t3=w_fn_v_must(t2,wc[4]);
(void)(t3);
W t4=w_fn_vt_stack();
W v3=t4;
for(;;){
if(!(((W)(wi(v2)>wi(v0)))))break;
v2=((W)(v2-UINT64_C(1)));
W t5=sys_get(v3,v2);
W t6=w_fn_v_drop(t5);
(void)(t6);
}
W t7=sys_put(v3,v0,v1);
(void)(t7);
W t8=sys_set(UINT64_C(3),((W)(v0+UINT64_C(1))));
(void)(t8);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_constant(W v0){
W t0=!!(((W)(wi(v0)<wi(UINT64_C(0))))); if(!t0){
W t1=sys_state(UINT64_C(6));
t0=!!(((W)(wi(v0)>=wi(t1))));
}
if(t0){
W t2=w_fn_vd_literal(wc[5]);
(void)(t2);
}
W t3=sys_state(UINT64_C(5));
W t4=sys_get(t3,v0);
return (t4);
return 0;
}
static W w_fn_vt_clear_frame(void){
W t0=w_fn_vt_frame();
W v0=t0;
W t1=sys_state(UINT64_C(4));
W t2=sys_get(t1,((W)(v0+UINT64_C(1))));
W t3=w_fn_vt_erase(t2);
(void)(t3);
W t4=sys_state(UINT64_C(1));
W t5=sys_set(UINT64_C(1),((W)(t4-UINT64_C(1))));
(void)(t5);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_trace(void){
W t0=sys_state(UINT64_C(1));
W v0=t0;
W v1=UINT64_C(0);
W t1=w_fn_v_block(UINT64_C(7),UINT64_C(0));
W v2=t1;
W t2=sys_state(UINT64_C(4));
W v3=t2;
for(;;){
W t3=!!(((W)(wi(v0)>wi(UINT64_C(0))))); if(t3){
t3=!!(((W)(wi(v1)<wi(UINT64_C(5)))));
}
if(!(t3))break;
v0=((W)(v0-UINT64_C(1)));
W t4; if(v1){
t4=wc[6];
}else{
t4=wc[7];
}
W v4=t4;
W t5=sys_len(v4);
W t6=w_fn_v_append_bytes(v2,v4,UINT64_C(0),t5);
(void)(t6);
W t7=sys_get(v3,((W)(v0*UINT64_C(3))));
W v5=t7;
W t8=w_fn_v_string(v5);
W t9=w_fn_v_size(v5);
W t10=w_fn_v_append_bytes(v2,t8,UINT64_C(32),t9);
(void)(t10);
v1=((W)(v1+UINT64_C(1)));
}
W t11=sys_put(ws(v2,UINT64_C(2),1),UINT64_C(0),UINT64_C(4));
(void)(t11);
return (v2);
return 0;
}
static W w_fn_vt_reject(W v0){
W t0=w_fn_v_string(v0);
(void)(t0);
W t1=sys_state(UINT64_C(8));
W t2=w_fn_v_must(((W)(!t1)),wc[8]);
(void)(t2);
W t3=w_fn_v_share(v0);
W t4=sys_set(UINT64_C(8),t3);
(void)(t4);
W t5=w_fn_vt_trace();
W t6=sys_set(UINT64_C(10),t5);
(void)(t6);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_tick(void){
W t0=sys_state(UINT64_C(7));
W v0=t0;
if(((W)(!v0))){
W t1=w_fn_vd_literal(wc[9]);
(void)(t1);
}
W t2=sys_set(UINT64_C(7),((W)(v0-UINT64_C(1))));
(void)(t2);
return (UINT64_C(0));
return 0;
}
static W w_fn_vt_field(W v0,W v1,W v2){
W t0=sys_len(v0);
W t1=w_fn_v_must(((W)(wi(((W)(v1+v2)))<=wi(t0))),wc[10]);
(void)(t1);
W v3=UINT64_C(0);
for(;;){
if(!(v2))break;
v2=((W)(v2-UINT64_C(1)));
W t2=sys_byte(v0,((W)(v1+v2)));
v3=((W)(ws(v3,UINT64_C(8),0)|t2));
}
return (v3);
return 0;
}
static W w_fn_vt_constants(W v0,W v1){
W t0=sys_len(v0);
W v2=t0;
W t1=!!(((W)(wi(v1)>=wi(UINT64_C(3))))); if(t1){
t1=!!(((W)(wi(v1)<=wi(UINT64_C(262144)))));
}
W t2=!!(t1); if(t2){
t2=!!(((W)(wi(v2)<=wi(UINT64_C(33554432)))));
}
W t3=w_fn_v_must(t2,wc[11]);
(void)(t3);
W t4=sys_new(((W)(v1*UINT64_C(8))));
W v3=t4;
W t5=sys_set(UINT64_C(5),v3);
(void)(t5);
W t6=sys_set(UINT64_C(6),v1);
(void)(t6);
W t7=sys_put(v3,UINT64_C(1),UINT64_C(1));
(void)(t7);
W t8=sys_put(v3,UINT64_C(2),UINT64_C(2));
(void)(t8);
W t9=w_fn_vh_primitives();
W v4=t9;
W v5=UINT64_C(3500);
W v6=UINT64_C(0);
W v7=UINT64_C(0);
for(;;){
W t10=w_fn_v_size(v4);
if(!(((W)(wi(v7)<wi(t10)))))break;
W t11=w_fn_v_item(v4,((W)(v7*UINT64_C(2))));
W t12=w_fn_v_size(t11);
W v8=t12;
if(((W)(wi(v8)<wi(v5)))){
v5=v8;
}
if(((W)(wi(v8)>wi(v6)))){
v6=v8;
}
v7=((W)(v7+UINT64_C(1)));
}
W v9=UINT64_C(3);
W v10=UINT64_C(0);
for(;;){
if(!(((W)(wi(v9)<wi(v1)))))break;
W t13=w_fn_vt_field(v0,v10,UINT64_C(1));
W v11=t13;
v10=((W)(v10+UINT64_C(1)));
W v12=UINT64_C(0);
if(((W)(v11==UINT64_C(105)))){
W t14=w_fn_vt_field(v0,v10,UINT64_C(8));
W t15=w_fn_v_int(t14);
v12=t15;
v10=((W)(v10+UINT64_C(8)));
}else{
W t16=w_fn_v_must(((W)(v11==UINT64_C(115))),wc[12]);
(void)(t16);
W t17=w_fn_vt_field(v0,v10,UINT64_C(4));
W v13=t17;
v10=((W)(v10+UINT64_C(4)));
W t18=!!(((W)(wi(v13)<=wi(UINT64_C(3499))))); if(t18){
t18=!!(((W)(wi(v13)<=wi(((W)(v2-v10))))));
}
W t19=w_fn_v_must(t18,wc[13]);
(void)(t19);
W t20=w_fn_v_copy(UINT64_C(4),v0,v10,v13);
v12=t20;
W t21=w_fn_vs_valid(v12);
(void)(t21);
v10=((W)(v10+v13));
W t22=!!(((W)(wi(v13)>=wi(v5)))); if(t22){
t22=!!(((W)(wi(v13)<=wi(v6))));
}
if(t22){
W t23=w_fn_vh_bind(v4,v12);
(void)(t23);
}
}
W t24=sys_put(v3,v9,v12);
(void)(t24);
v9=((W)(v9+UINT64_C(1)));
}
W t25=w_fn_v_drop(v4);
(void)(t25);
W t26=w_fn_v_must(((W)(v10==v2)),wc[14]);
(void)(t26);
return (UINT64_C(0));
return 0;
}
static W w_fn_main(W v0){
W t0=sys_set(UINT64_C(0),UINT64_C(1));
(void)(t0);
W t1=sys_new(UINT64_C(8192));
W t2=sys_set(UINT64_C(2),t1);
(void)(t2);
W t3=sys_new(((W)(UINT64_C(384)*UINT64_C(24))));
W t4=sys_set(UINT64_C(4),t3);
(void)(t4);
W t5=sys_set(UINT64_C(7),UINT64_C(3000000000));
(void)(t5);
W t6=sys_new(((W)(UINT64_C(256)*UINT64_C(8))));
W v1=t6;
W v2=UINT64_C(0);
for(;;){
if(!(((W)(wi(v2)<wi(UINT64_C(256))))))break;
W t7=w_fn_v_block(UINT64_C(4),UINT64_C(1));
W v3=t7;
W t8=w_fn_v_store(v3,UINT64_C(0),v2);
(void)(t8);
W t9=sys_put(v1,v2,v3);
(void)(t9);
v2=((W)(v2+UINT64_C(1)));
}
W t10=sys_set(UINT64_C(9),v1);
(void)(t10);
return (UINT64_C(0));
return 0;
}
static W w_fn_api_Begin(W v0,W v1,W v2){
W t0=!!(((W)(v2==UINT64_C(1)))); if(t0){
W t1=sys_state(UINT64_C(0));
t0=!!(((W)(!t1)));
}
W t2=w_fn_v_must(t0,wc[15]);
(void)(t2);
W t3=w_fn_main(UINT64_C(0));
(void)(t3);
W t4=w_fn_vt_constants(v0,v1);
(void)(t4);
W t5=sys_count();
W t6=w_fn_v_reserve(t5);
W v3=t6;
W v4=UINT64_C(0);
for(;;){
W t7=sys_count();
if(!(((W)(wi(v4)<wi(t7)))))break;
W t8=sys_arg(v4);
W t9=w_fn_v_literal(t8);
W v5=t9;
W t10=w_fn_vs_valid(v5);
(void)(t10);
W t11=w_fn_v_take(v3,v5);
(void)(t11);
v4=((W)(v4+UINT64_C(1)));
}
W t12=w_fn_vt_push(v3);
return (t12);
return 0;
}
static W w_fn_api_End(void){
W t0=sys_state(UINT64_C(8));
W v0=t0;
if(v0){
W t1=sys_emit(UINT64_C(1),wc[16],UINT64_C(0),UINT64_C(7));
(void)(t1);
W t2=w_fn_vs_emit(v0,UINT64_C(1));
(void)(t2);
W t3=sys_state(UINT64_C(10));
W t4=w_fn_vs_emit(t3,UINT64_C(1));
(void)(t4);
W t5=sys_emit(UINT64_C(1),wc[17],UINT64_C(0),UINT64_C(1));
(void)(t5);
return (UINT64_C(2));
}
W t6=sys_state(UINT64_C(1));
W t7=!!(((W)(t6==UINT64_C(0)))); if(t7){
W t8=sys_state(UINT64_C(3));
t7=!!(((W)(t8==UINT64_C(1))));
}
W t9=w_fn_v_must(t7,wc[18]);
(void)(t9);
W t10=w_fn_vt_take();
W v1=t10;
if(((W)(!v1))){
return (UINT64_C(0));
}
W t11=w_fn_v_number(v1);
return (t11);
return 0;
}
static W w_fn_api_Enter(W v0,W v1,W v2){
W t0=w_fn_vt_constant(v0);
W v3=t0;
W t1=w_fn_v_string(v3);
(void)(t1);
W t2=sys_state(UINT64_C(1));
W v4=t2;
W t3=sys_state(UINT64_C(4));
W v5=t3;
W t4=w_fn_v_must(((W)(wi(v4)<wi(UINT64_C(384)))),wc[19]);
(void)(t4);
W t5=!!(((W)(wi(v2)<=wi(UINT64_C(4096))))); if(t5){
t5=!!(((W)(wi(v1)<=wi(v2))));
}
W t6=!!(t5); if(t6){
t6=!!(((W)(wi(v1)<=wi(UINT64_C(128)))));
}
W t7=w_fn_v_must(t6,wc[20]);
(void)(t7);
W t8=w_fn_vt_first(v1);
W v6=t8;
W v7=((W)(v6+v2));
W t9=w_fn_vt_room(v7);
(void)(t9);
W t10=w_fn_vt_stack();
W t11=sys_fill(t10,((W)(UINT64_C(8)*((W)(v6+v1)))),((W)(UINT64_C(8)*((W)(v2-v1)))),UINT64_C(0));
(void)(t11);
W t12=sys_set(UINT64_C(3),v7);
(void)(t12);
W t13=sys_put(v5,((W)(UINT64_C(3)*v4)),v3);
(void)(t13);
W t14=sys_put(v5,((W)(((W)(UINT64_C(3)*v4))+UINT64_C(1))),v6);
(void)(t14);
W t15=sys_put(v5,((W)(((W)(UINT64_C(3)*v4))+UINT64_C(2))),v7);
(void)(t15);
W t16=sys_set(UINT64_C(1),((W)(v4+UINT64_C(1))));
(void)(t16);
return (UINT64_C(0));
return 0;
}
static W w_fn_api_Abort(void){
W t0=sys_state(UINT64_C(1));
if(((W)(wi(t0)>wi(UINT64_C(0))))){
W t1=w_fn_vt_clear_frame();
(void)(t1);
}
return ((UINT64_C(0)-UINT64_C(1)));
return 0;
}
static W w_fn_api_Return(void){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=sys_state(UINT64_C(3));
W v0=((W)(t1-UINT64_C(1)));
W t2=w_fn_vt_floor();
W v1=t2;
W t3=w_fn_v_must(((W)(wi(v0)>=wi(v1))),wc[1]);
(void)(t3);
W t4=w_fn_v_must(((W)(v0==v1)),wc[21]);
(void)(t4);
W t5=w_fn_vt_stack();
W t6=sys_get(t5,v0);
W v2=t6;
W t7=sys_set(UINT64_C(3),v0);
(void)(t7);
W t8=w_fn_vt_clear_frame();
(void)(t8);
W t9=w_fn_vt_push(v2);
return (t9);
return 0;
}
static W w_fn_api_Attempt(void){
W t0=sys_state(UINT64_C(8));
W v0=t0;
W t1=w_fn_v_map();
W v1=t1;
if(v0){
W t2=w_fn_vm_field(v1,wc[22],UINT64_C(1));
(void)(t2);
W t3=w_fn_vm_field(v1,wc[23],v0);
(void)(t3);
W t4=w_fn_v_drop(v0);
(void)(t4);
W t5=sys_set(UINT64_C(8),UINT64_C(0));
(void)(t5);
W t6=sys_state(UINT64_C(10));
W t7=w_fn_v_drop(t6);
(void)(t7);
W t8=sys_set(UINT64_C(10),UINT64_C(0));
(void)(t8);
}else{
W t9=w_fn_vt_take();
W v2=t9;
W t10=w_fn_vm_field(v1,wc[22],UINT64_C(2));
(void)(t10);
W t11=w_fn_vm_field(v1,wc[24],v2);
(void)(t11);
W t12=w_fn_v_drop(v2);
(void)(t12);
}
W t13=w_fn_vt_push(v1);
return (t13);
return 0;
}
static W w_fn_api_Tick(void){
W t0=w_fn_vt_tick();
return (t0);
return 0;
}
static W w_fn_api_Const(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_constant(v0);
W t2=w_fn_v_share(t1);
W t3=w_fn_vt_push(t2);
return (t3);
return 0;
}
static W w_fn_api_Load(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_stack();
W t2=w_fn_vt_slot(v0);
W t3=sys_get(t1,t2);
W t4=w_fn_v_share(t3);
W t5=w_fn_vt_push(t4);
return (t5);
return 0;
}
static W w_fn_api_Store(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_slot(v0);
W v1=t1;
W t2=w_fn_vt_take();
W t3=w_fn_vt_set(v1,t2);
return (t3);
return 0;
}
static W w_fn_api_Drop(void){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_take();
W t2=w_fn_v_drop(t1);
return (t2);
return 0;
}
static W w_fn_api_Array(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_first(v0);
W v1=t1;
W t2=w_fn_v_reserve(v0);
W v2=t2;
W v3=UINT64_C(0);
for(;;){
if(!(((W)(wi(v3)<wi(v0)))))break;
W t3=w_fn_vt_stack();
W t4=sys_get(t3,((W)(v1+v3)));
W t5=w_fn_v_take(v2,t4);
(void)(t5);
v3=((W)(v3+UINT64_C(1)));
}
W t6=sys_set(UINT64_C(3),v1);
(void)(t6);
W t7=w_fn_vt_push(v2);
return (t7);
return 0;
}
static W w_fn_api_Map(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_v_must(((W)(wd(v0,UINT64_C(2),1)==UINT64_C(0))),wc[25]);
(void)(t1);
W t2=w_fn_vt_first(v0);
W v1=t2;
W t3=w_fn_v_map();
W v2=t3;
W v3=UINT64_C(0);
W t4=w_fn_vt_stack();
W v4=t4;
for(;;){
if(!(((W)(wi(v3)<wi(v0)))))break;
W t5=sys_get(v4,((W)(v1+v3)));
W t6=sys_get(v4,((W)(((W)(v1+v3))+UINT64_C(1))));
W t7=w_fn_vm_set(v2,t5,t6,UINT64_C(1));
(void)(t7);
v3=((W)(v3+UINT64_C(2)));
}
W t8=w_fn_vt_result(v1,v2);
return (t8);
return 0;
}
static W w_fn_vi_pair(W v0,W v1,W v2){
W t0=w_fn_v_byte(v0,UINT64_C(0));
W v3=t0;
W t1=w_fn_v_size(v0);
W v4=t1;
if(((W)(v4==UINT64_C(1)))){
if(((W)(v3==UINT64_C(60)))){
W t2=w_fn_v_bool(((W)(wi(v1)<wi(v2))));
return (t2);
}
if(((W)(v3==UINT64_C(62)))){
W t3=w_fn_v_bool(((W)(wi(v1)>wi(v2))));
return (t3);
}
W t4=w_fn_v_number(v1);
W t5=w_fn_v_number(v2);
W t6=w_fn_vn_checked(t4,t5,v3);
W t7=w_fn_v_int(t6);
return (t7);
}
W t8=!!(((W)(v4==UINT64_C(2)))); if(t8){
W t9=w_fn_v_byte(v0,UINT64_C(1));
t8=!!(((W)(t9==UINT64_C(61))));
}
if(t8){
if(((W)(v3==UINT64_C(61)))){
W t10=w_fn_v_bool(((W)(v1==v2)));
return (t10);
}
if(((W)(v3==UINT64_C(33)))){
W t11=w_fn_v_bool(((W)(v1!=v2)));
return (t11);
}
if(((W)(v3==UINT64_C(60)))){
W t12=w_fn_v_bool(((W)(wi(v1)<=wi(v2))));
return (t12);
}
if(((W)(v3==UINT64_C(62)))){
W t13=w_fn_v_bool(((W)(wi(v1)>=wi(v2))));
return (t13);
}
}
W t14=w_fn_vo_binary(v0,v1,v2);
return (t14);
return 0;
}
static W w_fn_vt_pair(W v0,W v1,W v2,W v3,W v4){
W t0=w_fn_v_drop(v3);
(void)(t0);
W t1=w_fn_v_drop(v2);
(void)(t1);
W t2=sys_put(v0,v1,v4);
(void)(t2);
W t3=sys_set(UINT64_C(3),((W)(v1+UINT64_C(1))));
(void)(t3);
return (UINT64_C(0));
return 0;
}
static W w_fn_api_At(void){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_first(UINT64_C(2));
W v0=t1;
W t2=w_fn_vt_stack();
W v1=t2;
W t3=sys_get(v1,v0);
W v2=t3;
W t4=sys_get(v1,((W)(v0+UINT64_C(1))));
W v3=t4;
W t5=w_fn_v_at(v2,v3,UINT64_C(0),UINT64_C(0));
W t6=w_fn_vt_pair(v1,v0,v2,v3,t5);
return (t6);
return 0;
}
static W w_fn_api_Binary(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_first(UINT64_C(2));
W v1=t1;
W t2=w_fn_vt_stack();
W v2=t2;
W t3=w_fn_vt_constant(v0);
W v3=t3;
W t4=sys_get(v2,v1);
W v4=t4;
W t5=sys_get(v2,((W)(v1+UINT64_C(1))));
W v5=t5;
if(((W)(((W)(((W)(v4&v5))&UINT64_C(3)))==UINT64_C(3)))){
W t6=w_fn_vi_pair(v3,v4,v5);
W v6=t6;
W t7=sys_put(v2,v1,v6);
(void)(t7);
W t8=sys_set(UINT64_C(3),((W)(v1+UINT64_C(1))));
(void)(t8);
return (UINT64_C(0));
}
W t9=w_fn_vo_binary(v3,v4,v5);
W t10=w_fn_vt_pair(v2,v1,v4,v5,t9);
return (t10);
return 0;
}
static W w_fn_api_Unary(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_first(UINT64_C(1));
W v1=t1;
W t2=w_fn_vt_constant(v0);
W t3=w_fn_vt_stack();
W t4=sys_get(t3,v1);
W t5=w_fn_vo_unary(t2,t4);
W t6=w_fn_vt_result(v1,t5);
return (t6);
return 0;
}
static W w_fn_api_Host(W v0,W v1){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_first(v1);
W v2=t1;
W t2=w_fn_vt_stack();
W v3=t2;
W t3=w_fn_vt_constant(v0);
W t4=w_fn_v_string(t3);
W t5=sys_get(t4,UINT64_C(3));
W v4=((W)(t5&UINT64_C(65535)));
W t6=!!(((W)(wi(v4)>wi(UINT64_C(0))))); if(t6){
t6=!!(((W)(((W)(v4&UINT64_C(7)))==v1)));
}
W t7=!!(t6); if(t7){
t7=!!(((W)(wi(v1)<=wi(UINT64_C(5)))));
}
W t8=w_fn_v_must(t7,wc[26]);
(void)(t8);
W t9; if(((W)(wi(v1)>wi(UINT64_C(0))))){
W t10=sys_get(v3,v2);
t9=t10;
}else{
t9=UINT64_C(0);
}
W v5=t9;
W t11; if(((W)(wi(v1)>wi(UINT64_C(1))))){
W t12=sys_get(v3,((W)(v2+UINT64_C(1))));
t11=t12;
}else{
t11=UINT64_C(0);
}
W v6=t11;
W t13; if(((W)(wi(v1)>wi(UINT64_C(2))))){
W t14=sys_get(v3,((W)(v2+UINT64_C(2))));
t13=t14;
}else{
t13=UINT64_C(0);
}
W v7=t13;
W t15; if(((W)(wi(v1)>wi(UINT64_C(3))))){
W t16=sys_get(v3,((W)(v2+UINT64_C(3))));
t15=t16;
}else{
t15=UINT64_C(0);
}
W v8=t15;
W t17; if(((W)(wi(v1)>wi(UINT64_C(4))))){
W t18=sys_get(v3,((W)(v2+UINT64_C(4))));
t17=t18;
}else{
t17=UINT64_C(0);
}
W v9=t17;
W t19=w_fn_vh_call(ws(v4,UINT64_C(3),1),v5,v6,v7,v8,v9);
W v10=t19;
W t20=sys_state(UINT64_C(8));
if(t20){
return ((UINT64_C(0)-UINT64_C(1)));
}
W t21=w_fn_vt_result(v2,v10);
return (t21);
return 0;
}
static W w_fn_api_False(void){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_take();
W v0=t1;
W t2=w_fn_v_truth(v0);
W v1=((W)(!t2));
W t3=w_fn_v_drop(v0);
(void)(t3);
return (v1);
return 0;
}
static W w_fn_vt_shortcut(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_take();
W v1=t1;
W t2=w_fn_v_truth(v1);
W v2=((W)(t2==v0));
W t3=w_fn_v_drop(v1);
(void)(t3);
if(v2){
W t4=w_fn_v_bool(v0);
W t5=w_fn_vt_push(t4);
(void)(t5);
}
return (v2);
return 0;
}
static W w_fn_api_And(void){
W t0=w_fn_vt_shortcut(UINT64_C(0));
return (t0);
return 0;
}
static W w_fn_api_Or(void){
W t0=w_fn_vt_shortcut(UINT64_C(1));
return (t0);
return 0;
}
static W w_fn_api_Bool(void){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_take();
W v0=t1;
W t2=w_fn_v_truth(v0);
W t3=w_fn_v_bool(t2);
W v1=t3;
W t4=w_fn_v_drop(v0);
(void)(t4);
W t5=w_fn_vt_push(v1);
return (t5);
return 0;
}
static W w_fn_api_Snapshot(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_take();
W v1=t1;
W t2=w_fn_v_check(v1,UINT64_C(5));
(void)(t2);
W t3=w_fn_v_size(v1);
W t4=w_fn_v_seq(v1,UINT64_C(0),t3);
W v2=t4;
W t5=w_fn_v_drop(v1);
(void)(t5);
W t6=w_fn_vt_slot(v0);
W t7=w_fn_vt_set(t6,v2);
(void)(t7);
W t8=w_fn_vt_slot(((W)(v0+UINT64_C(1))));
W t9=w_fn_v_int(UINT64_C(0));
W t10=w_fn_vt_set(t8,t9);
(void)(t10);
return (UINT64_C(0));
return 0;
}
static W w_fn_api_Next(W v0){
W t0=w_fn_vt_tick();
(void)(t0);
W t1=w_fn_vt_stack();
W v1=t1;
W t2=w_fn_vt_slot(v0);
W t3=sys_get(v1,t2);
W v2=t3;
W t4=w_fn_v_check(v2,UINT64_C(5));
(void)(t4);
W t5=w_fn_vt_slot(((W)(v0+UINT64_C(1))));
W v3=t5;
W t6=sys_get(v1,v3);
W t7=w_fn_v_number(t6);
W v4=t7;
W t8=w_fn_v_size(v2);
W v5=t8;
W t9=!!(((W)(wi(v4)>=wi(UINT64_C(0))))); if(t9){
t9=!!(((W)(wi(v4)<=wi(v5))));
}
W t10=w_fn_v_must(t9,wc[27]);
(void)(t10);
if(((W)(wi(v4)<wi(v5)))){
W t11=w_fn_vt_slot(((W)(v0+UINT64_C(2))));
W t12=w_fn_v_item(v2,v4);
W t13=w_fn_v_share(t12);
W t14=w_fn_vt_set(t11,t13);
(void)(t14);
W t15=w_fn_v_int(((W)(v4+UINT64_C(1))));
W t16=w_fn_vt_set(v3,t15);
(void)(t16);
}
W t17=w_fn_v_bool(((W)(wi(v4)<wi(v5))));
W t18=w_fn_vt_push(t17);
return (t18);
return 0;
}
static W w_fn_vb_pair32(W v0,W v1,W v2){
W t0=!!(((W)(((W)(((W)(v1&v2))&UINT64_C(3)))!=UINT64_C(3)))); if(!t0){
W t1=w_fn_v_tag(v0);
t0=!!(((W)(t1!=UINT64_C(4))));
}
if(t0){
return (UINT64_C(0));
}
W t2=w_fn_v_number(v1);
W v3=t2;
W t3=w_fn_v_number(v2);
W v4=t3;
W t4=!!(((W)(wi(v3)<wi((UINT64_C(0)-UINT64_C(2147483648)))))); if(!t4){
t4=!!(((W)(wi(v3)>wi(UINT64_C(2147483647)))));
}
W t5=!!(t4); if(!t5){
t5=!!(((W)(wi(v4)<wi((UINT64_C(0)-UINT64_C(2147483648))))));
}
W t6=!!(t5); if(!t6){
t6=!!(((W)(wi(v4)>wi(UINT64_C(2147483647)))));
}
if(t6){
return (UINT64_C(0));
}
W t7=w_fn_v_size(v0);
W v5=t7;
W t8=!!(((W)(v5!=UINT64_C(1)))); if(t8){
t8=!!(((W)(v5!=UINT64_C(2))));
}
if(t8){
return (UINT64_C(0));
}
W t9=w_fn_v_byte(v0,UINT64_C(0));
W v6=t9;
if(((W)(v5==UINT64_C(2)))){
W t10=w_fn_v_byte(v0,UINT64_C(1));
if(((W)(t10!=UINT64_C(61)))){
return (UINT64_C(0));
}
if(((W)(v6==UINT64_C(61)))){
W t11=w_fn_v_bool(((W)(v3==v4)));
return (t11);
}
if(((W)(v6==UINT64_C(33)))){
W t12=w_fn_v_bool(((W)(v3!=v4)));
return (t12);
}
if(((W)(v6==UINT64_C(60)))){
W t13=w_fn_v_bool(((W)(wi(v3)<=wi(v4))));
return (t13);
}
if(((W)(v6==UINT64_C(62)))){
W t14=w_fn_v_bool(((W)(wi(v3)>=wi(v4))));
return (t14);
}
return (UINT64_C(0));
}
if(((W)(v6==UINT64_C(43)))){
W t15=w_fn_v_int(((W)(v3+v4)));
return (t15);
}
if(((W)(v6==UINT64_C(45)))){
W t16=w_fn_v_int(((W)(v3-v4)));
return (t16);
}
if(((W)(v6==UINT64_C(42)))){
W t17=w_fn_v_int(((W)(v3*v4)));
return (t17);
}
W t18=!!(((W)(v6==UINT64_C(37)))); if(t18){
t18=!!(v4);
}
if(t18){
W t19=w_fn_v_int(wd(v3,v4,1));
return (t19);
}
W t20=!!(((W)(v6==UINT64_C(47)))); if(t20){
t20=!!(v4);
}
if(t20){
W t21=w_fn_v_int(wd(v3,v4,0));
return (t21);
}
if(((W)(v6==UINT64_C(60)))){
W t22=w_fn_v_bool(((W)(wi(v3)<wi(v4))));
return (t22);
}
if(((W)(v6==UINT64_C(62)))){
W t23=w_fn_v_bool(((W)(wi(v3)>wi(v4))));
return (t23);
}
if(((W)(v6==UINT64_C(38)))){
W t24=w_fn_v_int(((W)(v3&v4)));
return (t24);
}
if(((W)(v6==UINT64_C(124)))){
W t25=w_fn_v_int(((W)(v3|v4)));
return (t25);
}
if(((W)(v6==UINT64_C(94)))){
W t26=w_fn_v_int(((W)(v3^v4)));
return (t26);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vb_tv_window(void){
W t0=w_fn_vt_stack();
W v0=t0;
W t1=w_fn_vt_slot(UINT64_C(0));
W t2=sys_get(v0,t1);
W v1=t2;
W t3=w_fn_vt_slot(UINT64_C(1));
W t4=sys_get(v0,t3);
W v2=t4;
W t5=w_fn_vt_slot(UINT64_C(2));
W t6=sys_get(v0,t5);
W v3=t6;
W t7=w_fn_vt_slot(UINT64_C(3));
W t8=sys_get(v0,t7);
W v4=t8;
W t9=w_fn_vt_slot(UINT64_C(4));
W t10=sys_get(v0,t9);
W v5=t10;
W t11=w_fn_vt_slot(UINT64_C(5));
W t12=sys_get(v0,t11);
W v6=t12;
W t13=w_fn_vt_slot(UINT64_C(6));
W t14=sys_get(v0,t13);
W v7=t14;
W t15=!!(v7); if(t15){
W t16=w_fn_v_tag(v7);
W t17=!!(((W)(t16!=UINT64_C(5)))); if(!t17){
t17=!!(((W)(v7==v4)));
}
W t18=!!(t17); if(!t18){
t18=!!(((W)(v7==v3)));
}
t15=!!(t18);
}
if(t15){
return (UINT64_C(0));
}
W t19=w_fn_v_tag(v1);
W t20=!!(((W)(t19!=UINT64_C(4)))); if(!t20){
W t21=w_fn_v_tag(v2);
t20=!!(((W)(t21!=UINT64_C(5))));
}
W t22=!!(t20); if(!t22){
W t23=w_fn_v_tag(v3);
t22=!!(((W)(t23!=UINT64_C(5))));
}
W t24=!!(t22); if(!t24){
W t25=w_fn_v_tag(v4);
t24=!!(((W)(t25!=UINT64_C(5))));
}
W t26=!!(t24); if(!t26){
t26=!!(((W)(((W)(((W)(v5&v6))&UINT64_C(3)))!=UINT64_C(3))));
}
W t27=!!(t26); if(!t27){
t27=!!(((W)(v2==v3)));
}
W t28=!!(t27); if(!t28){
t28=!!(((W)(v3==v4)));
}
W t29=!!(t28); if(!t29){
t29=!!(((W)(v2==v4)));
}
if(t29){
return (UINT64_C(0));
}
W t30=w_fn_v_size(v1);
W v8=t30;
W v9=wd(v8,UINT64_C(5),0);
W t31=w_fn_v_number(v5);
W v10=t31;
W t32=w_fn_v_number(v6);
W v11=t32;
W t33=!!(((W)(wi(v10)<wi(UINT64_C(0))))); if(!t33){
t33=!!(((W)(wi(v10)>=wi(v9))));
}
W t34=!!(t33); if(!t34){
t34=!!(((W)(wi(v11)<=wi(UINT64_C(0)))));
}
W t35=!!(t34); if(!t35){
t35=!!(((W)(wd(v8,UINT64_C(5),1)!=UINT64_C(0))));
}
if(t35){
return (UINT64_C(0));
}
if(((W)(wi(v11)>wi(UINT64_C(4096))))){
v11=UINT64_C(4096);
}
W t36=w_fn_vb_walk(v1,v2,v3,v4,v10,v11,v7);
W t37=w_fn_v_int(t36);
W t38=w_fn_vt_push(t37);
(void)(t38);
return (UINT64_C(1));
return 0;
}
static W w_fn_vb_leaf(W v0,W v1,W v2,W v3){
W t0=!!(((W)(wi(v3)<wi(UINT64_C(1))))); if(!t0){
W t1=w_fn_v_tag(v0);
t0=!!(((W)(t1!=UINT64_C(5))));
}
W t2=!!(t0); if(!t2){
W t3=w_fn_v_size(v0);
t2=!!(((W)(t3!=UINT64_C(3))));
}
W t4=!!(t2); if(!t4){
t4=!!(((W)(v0==v2)));
}
if(t4){
return (UINT64_C(0));
}
W t5=w_fn_v_item(v0,UINT64_C(0));
W v4=t5;
W t6=w_fn_v_item(v0,UINT64_C(1));
W v5=t6;
W t7=w_fn_v_item(v0,UINT64_C(2));
W v6=t7;
W t8=w_fn_v_tag(v4);
W t9=!!(((W)(t8!=UINT64_C(4)))); if(!t9){
t9=!!(((W)(((W)(((W)(v5&v6))&UINT64_C(3)))!=UINT64_C(3))));
}
if(t9){
return (UINT64_C(0));
}
W t10=w_fn_v_number(v5);
W v7=t10;
W t11=w_fn_v_number(v6);
W v8=t11;
W t12=w_fn_v_size(v2);
W v9=t12;
W v10=((W)(v9-v7));
W t13=w_fn_v_size(v4);
W v11=t13;
W t14=!!(((W)(wi(v10)<wi(UINT64_C(0))))); if(!t14){
t14=!!(((W)(wi(v10)>=wi(UINT64_C(8192)))));
}
W t15=!!(t14); if(!t15){
t15=!!(((W)(wi(v7)<wi(UINT64_C(0)))));
}
W t16=!!(t15); if(!t16){
t16=!!(((W)(wi(v8)<wi(v7))));
}
W t17=!!(t16); if(!t17){
t17=!!(((W)(wi(v8)>wi(UINT64_C(32)))));
}
W t18=!!(t17); if(!t18){
t18=!!(((W)(v11==UINT64_C(0))));
}
W t19=!!(t18); if(!t19){
t19=!!(((W)(wi(v11)>wi(UINT64_C(320)))));
}
W t20=!!(t19); if(!t20){
t20=!!(((W)(wd(v11,UINT64_C(5),1)!=UINT64_C(0))));
}
if(t20){
return (UINT64_C(0));
}
if(((W)(wi(v3)>wi(UINT64_C(64))))){
v3=UINT64_C(64);
}
W t21=w_fn_v_reserve(v8);
W v12=t21;
W t22=w_fn_v_reserve(UINT64_C(8));
W v13=t22;
W v14=v10;
for(;;){
if(!(((W)(wi(v14)<wi(v9)))))break;
W t23=w_fn_v_item(v2,v14);
W t24=w_fn_v_add(v12,t23);
(void)(t24);
v14=((W)(v14+UINT64_C(1)));
}
for(;;){
if(!(((W)(wi(v14)<wi(((W)(v10+v8)))))))break;
W t25=w_fn_v_take(v12,UINT64_C(0));
(void)(t25);
v14=((W)(v14+UINT64_C(1)));
}
W t26=w_fn_vb_walk(v4,v1,v12,v13,UINT64_C(0),v3,UINT64_C(0));
W v15=t26;
W v16=((W)(ws(v15,UINT64_C(14),1)*UINT64_C(5)));
W v17=((W)(v15&UINT64_C(8191)));
W t27=w_fn_v_drop(v12);
(void)(t27);
W t28=!!(((W)(wi(v16)>=wi(v11)))); if(!t28){
W t29=w_fn_v_byte(v4,v16);
t28=!!(((W)(t29!=UINT64_C(11))));
}
W t30=!!(t28); if(!t30){
W t31=w_fn_v_size(v13);
t30=!!(((W)(t31!=UINT64_C(1))));
}
if(t30){
W t32=w_fn_v_drop(v13);
(void)(t32);
return (UINT64_C(0));
}
if(((W)(v17==v3))){
W t33=w_fn_vt_tick();
(void)(t33);
}
for(;;){
if(!(((W)(wi(v9)>wi(v10)))))break;
W t34=w_fn_v_pop(v2);
W t35=w_fn_v_drop(t34);
(void)(t35);
v9=((W)(v9-UINT64_C(1)));
}
W t36=w_fn_v_pop(v13);
W t37=w_fn_v_take(v2,t36);
(void)(t37);
W t38=w_fn_v_drop(v13);
(void)(t38);
return (((W)(v17+UINT64_C(1))));
return 0;
}
static W w_fn_vb_walk(W v0,W v1,W v2,W v3,W v4,W v5,W v6){
W t0=w_fn_v_size(v0);
W v7=t0;
W v8=wd(v7,UINT64_C(5),0);
W v9=UINT64_C(0);
W v10=UINT64_C(0);
W t1=w_fn_v_size(v1);
W v11=t1;
W t2=w_fn_v_size(v2);
W v12=t2;
for(;;){
W t3=!!(((W)(wi(v10)<wi(v5)))); if(t3){
t3=!!(((W)(wi(v4)<wi(v8))));
}
if(!(t3))break;
W v13=((W)(v4*UINT64_C(5)));
W t4=w_fn_v_byte(v0,v13);
W v14=t4;
W t5=w_fn_vn_read4(v0,((W)(v13+UINT64_C(1))),v7);
W v15=t5;
W v16=((W)(v4+UINT64_C(1)));
W t6=w_fn_v_size(v3);
W v17=t6;
W t7=w_fn_vt_tick();
(void)(t7);
if(((W)(v14==UINT64_C(0)))){
W t8=!!(((W)(wi(v15)>=wi(v11)))); if(!t8){
t8=!!(((W)(wi(v17)>=wi(UINT64_C(8192)))));
}
if(t8){
break;
}
W t9=w_fn_v_item(v1,v15);
W t10=w_fn_v_add(v3,t9);
(void)(t10);
}else{
if(((W)(v14==UINT64_C(1)))){
W t11=!!(((W)(wi(v15)>=wi(v12)))); if(!t11){
t11=!!(((W)(wi(v17)>=wi(UINT64_C(8192)))));
}
if(t11){
break;
}
W t12=w_fn_v_item(v2,v15);
W t13=w_fn_v_add(v3,t12);
(void)(t13);
}else{
if(((W)(v14==UINT64_C(2)))){
W t14=!!(((W)(wi(v15)>=wi(v12)))); if(!t14){
t14=!!(((W)(v17==UINT64_C(0))));
}
if(t14){
break;
}
W t15=w_fn_v_item(v2,v15);
W v18=t15;
W t16=w_fn_v_pop(v3);
W t17=sys_put(ws(v2,UINT64_C(2),1),((W)(UINT64_C(4)+v15)),t16);
(void)(t17);
W t18=w_fn_v_drop(v18);
(void)(t18);
}else{
if(((W)(v14==UINT64_C(7)))){
W t19=!!(((W)(wi(v15)>=wi(v11)))); if(!t19){
t19=!!(((W)(wi(v17)<wi(UINT64_C(2)))));
}
if(t19){
break;
}
W t20=w_fn_v_item(v1,v15);
W t21=w_fn_v_item(v3,((W)(v17-UINT64_C(2))));
W t22=w_fn_v_item(v3,((W)(v17-UINT64_C(1))));
W t23=w_fn_vb_pair32(t20,t21,t22);
W v19=t23;
if(((W)(!v19))){
break;
}
W t24=sys_put(ws(v3,UINT64_C(2),1),UINT64_C(2),((W)(v17-UINT64_C(1))));
(void)(t24);
W t25=sys_put(ws(v3,UINT64_C(2),1),((W)(v17+UINT64_C(2))),v19);
(void)(t25);
}else{
if(((W)(v14==UINT64_C(9)))){
W t26=!!(((W)(!v6))); if(!t26){
W t27=w_fn_v_size(v6);
t26=!!(((W)(wi(v15)>=wi(t27))));
}
if(t26){
break;
}
W t28=w_fn_v_item(v6,v15);
W t29=w_fn_vb_leaf(t28,v1,v3,((W)(((W)(v5-v10))-UINT64_C(2))));
W v20=t29;
if(((W)(!v20))){
break;
}
v10=((W)(v10+v20));
v9=UINT64_C(1);
}else{
if(((W)(v14==UINT64_C(12)))){
if(((W)(wi(v15)>=wi(v8)))){
break;
}
v16=v15;
}else{
if(((W)(v14==UINT64_C(13)))){
W t30=!!(((W)(wi(v15)>=wi(v8)))); if(!t30){
t30=!!(((W)(v17==UINT64_C(0))));
}
if(t30){
break;
}
W t31=w_fn_v_pop(v3);
W v21=t31;
W t32=w_fn_v_truth(v21);
if(((W)(!t32))){
v16=v15;
}
W t33=w_fn_v_drop(v21);
(void)(t33);
}else{
break;
}
}
}
}
}
}
}
v4=v16;
v10=((W)(v10+UINT64_C(1)));
}
return (((W)(((W)(((W)(v4*UINT64_C(16384)))+((W)(v9*UINT64_C(8192)))))+v10)));
return 0;
}
static W w_fn_vfp_new(W v0){
W t0=sys_new(UINT64_C(1032));
W v1=t0;
if(v0){
W t1=sys_put(v1,UINT64_C(0),UINT64_C(1));
(void)(t1);
W t2=sys_put(v1,UINT64_C(1),v0);
(void)(t2);
}
return (v1);
return 0;
}
static W w_fn_vfp_scale(W v0,W v1,W v2,W v3){
W t0=sys_get(v0,UINT64_C(0));
W v4=t0;
W v5=UINT64_C(1);
for(;;){
if(!(((W)(wi(v5)<=wi(v4)))))break;
W t1=sys_get(v0,v5);
W v6=((W)(((W)(t1*v2))+v3));
v3=wd(v6,v1,0);
W t2=sys_put(v0,v5,((W)(v6-((W)(v3*v1)))));
(void)(t2);
v5=((W)(v5+UINT64_C(1)));
}
if(v3){
W t3=!!(((W)(wi(v4)>=wi(UINT64_C(128))))); if(!t3){
t3=!!(((W)(wi(v3)<wi(UINT64_C(0)))));
}
W t4=!!(t3); if(!t4){
t4=!!(((W)(wi(v3)>=wi(v1))));
}
if(t4){
W t5=w_fn_vd_literal(wc[28]);
(void)(t5);
}
W t6=sys_put(v0,((W)(v4+UINT64_C(1))),v3);
(void)(t6);
W t7=sys_put(v0,UINT64_C(0),((W)(v4+UINT64_C(1))));
(void)(t7);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vfp_power(W v0,W v1,W v2){
for(;;){
if(!(((W)(wi(v2)>=wi(UINT64_C(29))))))break;
W t0=w_fn_vfp_scale(v0,v1,UINT64_C(536870912),UINT64_C(0));
(void)(t0);
v2=((W)(v2-UINT64_C(29)));
}
if(((W)(wi(v2)>wi(UINT64_C(0))))){
W t1=w_fn_vfp_scale(v0,v1,ws(UINT64_C(1),v2,0),UINT64_C(0));
return (t1);
}
for(;;){
if(!(((W)(wi(v2)<=wi((UINT64_C(0)-UINT64_C(12)))))))break;
W t2=w_fn_vfp_scale(v0,v1,UINT64_C(244140625),UINT64_C(0));
(void)(t2);
v2=((W)(v2+UINT64_C(12)));
}
W v3=UINT64_C(1);
for(;;){
if(!(((W)(wi(v2)<wi(UINT64_C(0))))))break;
v3=((W)(v3*UINT64_C(5)));
v2=((W)(v2+UINT64_C(1)));
}
if(((W)(v3!=UINT64_C(1)))){
W t3=w_fn_vfp_scale(v0,v1,v3,UINT64_C(0));
(void)(t3);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vfp_bits(W v0){
W t0=sys_get(v0,UINT64_C(0));
W v1=t0;
W t1=sys_get(v0,v1);
W v2=t1;
W v3=((W)(UINT64_C(30)*((W)(v1-UINT64_C(1)))));
for(;;){
if(!(v2))break;
v2=ws(v2,UINT64_C(1),1);
v3=((W)(v3+UINT64_C(1)));
}
return (v3);
return 0;
}
static W w_fn_vfp_order(W v0,W v1){
W t0=sys_get(v0,UINT64_C(0));
W v2=t0;
W t1=sys_get(v1,UINT64_C(0));
W v3=((W)(v2-t1));
if(v3){
return (v3);
}
for(;;){
if(!(((W)(wi(v2)>wi(UINT64_C(0))))))break;
W t2=sys_get(v0,v2);
W t3=sys_get(v1,v2);
v3=((W)(t2-t3));
if(v3){
return (v3);
}
v2=((W)(v2-UINT64_C(1)));
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vfp_sub(W v0,W v1){
W t0=sys_get(v0,UINT64_C(0));
W v2=t0;
W t1=sys_get(v1,UINT64_C(0));
W v3=t1;
W v4=UINT64_C(0);
W v5=UINT64_C(1);
for(;;){
W t2=!!(((W)(wi(v5)<=wi(v3)))); if(!t2){
t2=!!(v4);
}
if(!(t2))break;
W t3=sys_get(v0,v5);
W v6=((W)(t3-v4));
if(((W)(wi(v5)<=wi(v3)))){
W t4=sys_get(v1,v5);
v6=((W)(v6-t4));
}
v4=((W)(wi(v6)<wi(UINT64_C(0))));
W t5=sys_put(v0,v5,((W)(v6&UINT64_C(1073741823))));
(void)(t5);
v5=((W)(v5+UINT64_C(1)));
}
for(;;){
W t6=!!(((W)(wi(v2)>wi(UINT64_C(0))))); if(t6){
W t7=sys_get(v0,v2);
t6=!!(((W)(!t7)));
}
if(!(t6))break;
v2=((W)(v2-UINT64_C(1)));
}
W t8=sys_put(v0,UINT64_C(0),v2);
(void)(t8);
return (UINT64_C(0));
return 0;
}
static W w_fn_vfp_round(W v0,W v1,W v2){
W v3=UINT64_C(1073741824);
if(((W)(wi(v2)>=wi(UINT64_C(0))))){
W t0=w_fn_vfp_power(v0,v3,(UINT64_C(0)-v2));
(void)(t0);
}else{
W t1=w_fn_vfp_power(v1,v3,v2);
(void)(t1);
}
W t2=w_fn_vfp_bits(v0);
W t3=w_fn_vfp_bits(v1);
W v4=((W)(t2-t3));
if(((W)(wi(v4)>wi(UINT64_C(0))))){
W t4=w_fn_vfp_power(v1,v3,v4);
(void)(t4);
}
if(((W)(wi(v4)<wi(UINT64_C(0))))){
W t5=w_fn_vfp_power(v0,v3,(UINT64_C(0)-v4));
(void)(t5);
}
W t6=w_fn_vfp_order(v0,v1);
if(((W)(wi(t6)<wi(UINT64_C(0))))){
W t7=w_fn_vfp_scale(v0,v3,UINT64_C(2),UINT64_C(0));
(void)(t7);
v4=((W)(v4-UINT64_C(1)));
}
W v5=((W)(v4+v2));
W t8=!!(((W)(wi(v5)>wi(UINT64_C(1023))))); if(!t8){
t8=!!(((W)(wi(v5)<wi((UINT64_C(0)-UINT64_C(1075))))));
}
if(t8){
return ((UINT64_C(0)-UINT64_C(1)));
}
if(((W)(v5==(UINT64_C(0)-UINT64_C(1075))))){
W t9=w_fn_vfp_order(v0,v1);
W t10; if(((W)(wi(t9)>wi(UINT64_C(0))))){
t10=UINT64_C(1);
}else{
t10=(UINT64_C(0)-UINT64_C(1));
}
return (t10);
}
W t11; if(((W)(wi(v5)<wi((UINT64_C(0)-UINT64_C(1022)))))){
t11=((W)(v5+UINT64_C(1074)));
}else{
t11=UINT64_C(52);
}
W v6=t11;
W v7=UINT64_C(1);
W t12=w_fn_vfp_sub(v0,v1);
(void)(t12);
for(;;){
if(!(v6))break;
W t13=sys_get(v0,UINT64_C(0));
if(((W)(!t13))){
v7=ws(v7,v6,0);
break;
}
v7=ws(v7,UINT64_C(1),0);
W t14=w_fn_vfp_scale(v0,v3,UINT64_C(2),UINT64_C(0));
(void)(t14);
W t15=w_fn_vfp_order(v0,v1);
if(((W)(wi(t15)>=wi(UINT64_C(0))))){
W t16=w_fn_vfp_sub(v0,v1);
(void)(t16);
v7=((W)(v7+UINT64_C(1)));
}
v6=((W)(v6-UINT64_C(1)));
}
W t17=w_fn_vfp_scale(v0,v3,UINT64_C(2),UINT64_C(0));
(void)(t17);
W t18=w_fn_vfp_order(v0,v1);
W v8=t18;
W t19=!!(((W)(wi(v8)>wi(UINT64_C(0))))); if(!t19){
W t20=!!(((W)(v8==UINT64_C(0)))); if(t20){
t20=!!(((W)(v7&UINT64_C(1))));
}
t19=!!(t20);
}
if(t19){
v7=((W)(v7+UINT64_C(1)));
}
if(((W)(wi(v5)>=wi((UINT64_C(0)-UINT64_C(1022)))))){
v7=((W)(v7+ws(((W)(v5+UINT64_C(1022))),UINT64_C(52),0)));
}
if(((W)(wi(v7)>=wi(ws(UINT64_C(2047),UINT64_C(52),0))))){
return ((UINT64_C(0)-UINT64_C(1)));
}
return (v7);
return 0;
}
static W w_fn_vfp_read_inner(W v0,W v1,W v2,W v3){
W v4=v1;
W v5=((W)(v1+v2));
W v6=UINT64_C(0);
W t0=!!(((W)(wi(v2)<wi(UINT64_C(1))))); if(!t0){
t0=!!(((W)(wi(v2)>wi(UINT64_C(33554432)))));
}
if(t0){
return ((UINT64_C(0)-UINT64_C(1)));
}
W t1=sys_byte(v0,v4);
if(((W)(t1==UINT64_C(45)))){
v6=ws(UINT64_C(1),UINT64_C(63),0);
v4=((W)(v4+UINT64_C(1)));
}
W v7=UINT64_C(0);
W v8=UINT64_C(0);
W v9=UINT64_C(0);
W v10=UINT64_C(0);
W v11=UINT64_C(0);
W v12=UINT64_C(0);
W v13=UINT64_C(1);
for(;;){
if(!(((W)(wi(v4)<wi(v5)))))break;
W t2=sys_byte(v0,v4);
W v14=t2;
v4=((W)(v4+UINT64_C(1)));
W t3=!!(((W)(v14==UINT64_C(46)))); if(t3){
t3=!!(((W)(!v7)));
}
if(t3){
v7=UINT64_C(1);
continue;
}
W t4=!!(((W)(v14==UINT64_C(69)))); if(!t4){
t4=!!(((W)(v14==UINT64_C(101))));
}
if(t4){
W v15=UINT64_C(0);
W t5=!!(((W)(wi(v4)<wi(v5)))); if(t5){
W t6=sys_byte(v0,v4);
W t7=!!(((W)(t6==UINT64_C(45)))); if(!t7){
W t8=sys_byte(v0,v4);
t7=!!(((W)(t8==UINT64_C(43))));
}
t5=!!(t7);
}
if(t5){
W t9=sys_byte(v0,v4);
v15=((W)(t9==UINT64_C(45)));
v4=((W)(v4+UINT64_C(1)));
}
if(((W)(v4==v5))){
return ((UINT64_C(0)-UINT64_C(1)));
}
W v16=UINT64_C(0);
for(;;){
if(!(((W)(wi(v4)<wi(v5)))))break;
W t10=sys_byte(v0,v4);
W v17=((W)(t10-UINT64_C(48)));
v4=((W)(v4+UINT64_C(1)));
W t11=!!(((W)(wi(v17)<wi(UINT64_C(0))))); if(!t11){
t11=!!(((W)(wi(v17)>wi(UINT64_C(9)))));
}
if(t11){
return ((UINT64_C(0)-UINT64_C(1)));
}
if(((W)(wi(v16)<wi(UINT64_C(100000000))))){
v16=((W)(((W)(UINT64_C(10)*v16))+v17));
}
}
W t12; if(v15){
t12=(UINT64_C(0)-v16);
}else{
t12=v16;
}
v10=((W)(v10+t12));
break;
}
W t13=!!(((W)(wi(v14)<wi(UINT64_C(48))))); if(!t13){
t13=!!(((W)(wi(v14)>wi(UINT64_C(57)))));
}
if(t13){
return ((UINT64_C(0)-UINT64_C(1)));
}
v8=UINT64_C(1);
v10=((W)(v10-v7));
W t14=!!(((W)(v14==UINT64_C(48)))); if(t14){
t14=!!(((W)(!v9)));
}
if(t14){
continue;
}
if(((W)(wi(v9)<wi(UINT64_C(768))))){
v12=((W)(((W)(((W)(v12*UINT64_C(10)))+v14))-UINT64_C(48)));
v13=((W)(v13*UINT64_C(10)));
v9=((W)(v9+UINT64_C(1)));
if(((W)(v13==UINT64_C(1000000000)))){
W t15=w_fn_vfp_scale(v3,UINT64_C(1073741824),v13,v12);
(void)(t15);
v13=UINT64_C(1);
v12=UINT64_C(0);
}
}else{
v10=((W)(v10+UINT64_C(1)));
if(((W)(v14!=UINT64_C(48)))){
v11=UINT64_C(1);
}
}
}
if(((W)(!v8))){
return ((UINT64_C(0)-UINT64_C(1)));
}
if(((W)(!v9))){
return (v6);
}
W t16=!!(((W)(wi(((W)(v10+v9)))>wi(UINT64_C(309))))); if(!t16){
t16=!!(((W)(wi(((W)(v10+v9)))<wi((UINT64_C(0)-UINT64_C(323))))));
}
if(t16){
return ((UINT64_C(0)-UINT64_C(1)));
}
if(((W)(v13!=UINT64_C(1)))){
W t17=w_fn_vfp_scale(v3,UINT64_C(1073741824),v13,v12);
(void)(t17);
}
if(v11){
W t18=w_fn_vfp_scale(v3,UINT64_C(1073741824),UINT64_C(10),UINT64_C(1));
(void)(t18);
v10=((W)(v10-UINT64_C(1)));
}
W t19=w_fn_vfp_new(UINT64_C(1));
W v18=t19;
W t20=w_fn_vfp_round(v3,v18,v10);
W v19=t20;
W t21=sys_free(v18);
(void)(t21);
return (((W)(v19|v6)));
return 0;
}
static W w_fn_vfp_read(W v0,W v1,W v2){
W t0=w_fn_vfp_new(UINT64_C(0));
W v3=t0;
W t1=w_fn_vfp_read_inner(v0,v1,v2,v3);
W v4=t1;
W t2=sys_free(v3);
(void)(t2);
return (v4);
return 0;
}
static W w_fn_vfp_pow10(W v0){
W v1=UINT64_C(1);
for(;;){
if(!(((W)(wi(v0)>wi(UINT64_C(0))))))break;
v1=((W)(UINT64_C(10)*v1));
v0=((W)(v0-UINT64_C(1)));
}
return (v1);
return 0;
}
static W w_fn_vfp_product(W v0,W v1){
W v2=UINT64_C(1000000000);
W v3=wd(v1,v2,0);
W v4=((W)(v1-((W)(v3*v2))));
W t0=w_fn_vfp_new(UINT64_C(0));
W v5=t0;
W v6=UINT64_C(0);
W v7=UINT64_C(1);
W v8=UINT64_C(0);
W v9=UINT64_C(0);
W t1=sys_get(v0,UINT64_C(0));
W v10=t1;
for(;;){
W t2=!!(((W)(wi(v7)<=wi(((W)(v10+UINT64_C(1))))))); if(!t2){
t2=!!(v8);
}
if(!(t2))break;
W t3; if(((W)(wi(v7)<=wi(v10)))){
W t4=sys_get(v0,v7);
t3=t4;
}else{
t3=UINT64_C(0);
}
W v11=t3;
W v12=((W)(((W)(((W)(v11*v4))+((W)(v9*v3))))+v8));
v9=v11;
v8=wd(v12,v2,0);
W v13=((W)(v12-((W)(v8*v2))));
if(v13){
W t5=sys_put(v5,v7,v13);
(void)(t5);
v6=v7;
}
v7=((W)(v7+UINT64_C(1)));
}
W t6=sys_put(v5,UINT64_C(0),v6);
(void)(t6);
return (v5);
return 0;
}
static W w_fn_vfp_places(W v0){
W t0=sys_get(v0,UINT64_C(0));
W v1=t0;
W t1=sys_get(v0,v1);
W v2=t1;
W v3=((W)(((W)(v1-UINT64_C(1)))*UINT64_C(9)));
for(;;){
if(!(v2))break;
v3=((W)(v3+UINT64_C(1)));
v2=wd(v2,UINT64_C(10),0);
}
return (v3);
return 0;
}
static W w_fn_vfp_head(W v0,W v1){
W t0=sys_get(v0,UINT64_C(0));
W v2=t0;
W v3=UINT64_C(0);
W v4=UINT64_C(1000000000);
if(((W)(wi(v1)<=wi(UINT64_C(0))))){
for(;;){
if(!(((W)(wi(v2)>wi(UINT64_C(0))))))break;
W t1=sys_get(v0,v2);
v3=((W)(((W)(v3*v4))+t1));
v2=((W)(v2-UINT64_C(1)));
}
W t2=w_fn_vfp_pow10((UINT64_C(0)-v1));
return (((W)(((W)(UINT64_C(2)*v3))*t2)));
}
W v5=wd(v1,UINT64_C(9),0);
W t3=w_fn_vfp_pow10(wd(v1,UINT64_C(9),1));
W v6=t3;
W v7=UINT64_C(0);
for(;;){
if(!(((W)(wi(v2)>wi(v5)))))break;
W t4=sys_get(v0,v2);
W v8=((W)(((W)(v7*v4))+t4));
v3=((W)(((W)(v3*v4))+wd(v8,v6,0)));
v7=wd(v8,v6,1);
v2=((W)(v2-UINT64_C(1)));
}
for(;;){
W t5=!!(((W)(wi(v2)>wi(UINT64_C(0))))); if(t5){
t5=!!(((W)(!v7)));
}
if(!(t5))break;
W t6=sys_get(v0,v2);
v7=t6;
v2=((W)(v2-UINT64_C(1)));
}
return (((W)(((W)(UINT64_C(2)*v3))+((W)(v7!=UINT64_C(0))))));
return 0;
}
static W w_fn_vfp_side(W v0,W v1,W v2){
W t0=w_fn_vfp_product(v0,v1);
W v3=t0;
W t1=w_fn_vfp_head(v3,v2);
W v4=t1;
W t2=sys_free(v3);
(void)(t2);
return (v4);
return 0;
}
static W w_fn_vfp_write_number(W v0,W v1,W v2,W v3){
for(;;){
if(!(((W)(wi(v2)>wi(UINT64_C(0))))))break;
v2=((W)(v2-UINT64_C(1)));
W t0=sys_store(v0,((W)(v1+v2)),((W)(UINT64_C(48)+wd(v3,UINT64_C(10),1))));
(void)(t0);
v3=wd(v3,UINT64_C(10),0);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vfp_scientific(W v0,W v1,W v2,W v3){
W t0; if(((W)(wi(v3)<wi(UINT64_C(0))))){
t0=(UINT64_C(0)-v3);
}else{
t0=v3;
}
W v4=t0;
W t1; if(((W)(wi(v4)>=wi(UINT64_C(100))))){
t1=UINT64_C(3);
}else{
t1=UINT64_C(2);
}
W v5=t1;
W v6=((W)(((W)(v0+v2))+((W)(wi(v2)>wi(UINT64_C(1))))));
W t2=sys_new(((W)(((W)(v6+UINT64_C(2)))+v5)));
W v7=t2;
if(v0){
W t3=sys_store(v7,UINT64_C(0),UINT64_C(45));
(void)(t3);
}
if(((W)(wi(v2)>wi(UINT64_C(1))))){
W t4=w_fn_vfp_pow10(((W)(v2-UINT64_C(1))));
W v8=t4;
W t5=w_fn_vfp_write_number(v7,((W)(v0+UINT64_C(2))),((W)(v2-UINT64_C(1))),wd(v1,v8,1));
(void)(t5);
v1=wd(v1,v8,0);
W t6=sys_store(v7,((W)(v0+UINT64_C(1))),UINT64_C(46));
(void)(t6);
}
W t7=sys_store(v7,v0,((W)(UINT64_C(48)+v1)));
(void)(t7);
W t8=sys_store(v7,v6,UINT64_C(101));
(void)(t8);
W t9; if(((W)(wi(v3)<wi(UINT64_C(0))))){
t9=UINT64_C(45);
}else{
t9=UINT64_C(43);
}
W t10=sys_store(v7,((W)(v6+UINT64_C(1))),t9);
(void)(t10);
W t11=w_fn_vfp_write_number(v7,((W)(v6+UINT64_C(2))),v5,v4);
(void)(t11);
return (v7);
return 0;
}
static W w_fn_vfp_digits(W v0){
W v1=ws(v0,UINT64_C(63),1);
W v2=((W)(ws(v0,UINT64_C(52),1)&UINT64_C(2047)));
W v3=((W)(v0&UINT64_C(4503599627370495)));
if(((W)(v2==UINT64_C(2047)))){
W t0=w_fn_vd_literal(wc[29]);
return (t0);
}
W t1=!!(((W)(!v2))); if(t1){
t1=!!(((W)(!v3)));
}
if(t1){
W t2=w_fn_vfp_scientific(v1,UINT64_C(0),UINT64_C(1),UINT64_C(0));
return (t2);
}
W t3=!!(((W)(!v3))); if(t3){
t3=!!(((W)(wi(v2)>wi(UINT64_C(1)))));
}
W t4; if(t3){
t4=UINT64_C(1);
}else{
t4=UINT64_C(2);
}
W v4=t4;
W v5=(UINT64_C(0)-UINT64_C(1076));
if(v2){
v3=((W)(v3+UINT64_C(4503599627370496)));
v5=((W)(v2-UINT64_C(1077)));
}
W t5=w_fn_vfp_new(UINT64_C(1));
W v6=t5;
W t6=w_fn_vfp_power(v6,UINT64_C(1000000000),v5);
(void)(t6);
W t7=w_fn_vfp_product(v6,((W)(UINT64_C(4)*v3)));
W v7=t7;
W t8=w_fn_vfp_places(v7);
W v8=t8;
W v9=((W)(v8-UINT64_C(18)));
W t9; if(((W)(wi(v5)<wi(UINT64_C(0))))){
t9=v5;
}else{
t9=UINT64_C(0);
}
W v10=((W)(((W)(v8-UINT64_C(1)))+t9));
W t10=w_fn_vfp_head(v7,v9);
W v11=t10;
W t11=sys_free(v7);
(void)(t11);
W t12=w_fn_vfp_side(v6,((W)(((W)(UINT64_C(4)*v3))-v4)),v9);
W v12=t12;
W t13=w_fn_vfp_side(v6,((W)(((W)(UINT64_C(4)*v3))+UINT64_C(2))),v9);
W v13=t13;
W t14=sys_free(v6);
(void)(t14);
W v14=((W)(ws(v12,UINT64_C(1),1)+((W)(((W)(v12|v3))&UINT64_C(1)))));
W t15=!!(((W)(v3&UINT64_C(1)))); if(t15){
t15=!!(((W)(!((W)(v13&UINT64_C(1))))));
}
W v15=((W)(ws(v13,UINT64_C(1),1)-t15));
W v16=ws(v11,UINT64_C(1),1);
W v17=UINT64_C(100000000000000000);
W v18=UINT64_C(1);
for(;;){
if(!(((W)(wi(v18)<=wi(UINT64_C(17))))))break;
W v19=wd(v16,v17,0);
W v20=((W)(v19*v17));
W v21=((W)(v20+v17));
W v22=((W)(wi(v20)>=wi(v14)));
W v23=((W)(wi(v21)<=wi(v15)));
W t16=!!(v22); if(!t16){
t16=!!(v23);
}
if(t16){
W v24=((W)(((W)(UINT64_C(2)*v20))+v17));
W t17=!!(((W)(!v22))); if(!t17){
W t18=!!(v23); if(t18){
W t19=!!(((W)(wi(v11)>wi(v24)))); if(!t19){
W t20=!!(((W)(v11==v24))); if(t20){
t20=!!(((W)(v19&UINT64_C(1))));
}
t19=!!(t20);
}
t18=!!(t19);
}
t17=!!(t18);
}
if(t17){
v19=((W)(v19+UINT64_C(1)));
}
W t21=w_fn_vfp_pow10(v18);
if(((W)(v19==t21))){
v19=UINT64_C(1);
v10=((W)(v10+UINT64_C(1)));
v18=UINT64_C(1);
}
W t22=w_fn_vfp_scientific(v1,v19,v18,v10);
return (t22);
}
v18=((W)(v18+UINT64_C(1)));
v17=wd(v17,UINT64_C(10),0);
}
W t23=w_fn_vd_literal(wc[30]);
return (t23);
return 0;
}
static W w_fn_vd_part(W v0){
W t0=sys_len(v0);
W t1=sys_emit(UINT64_C(1),v0,UINT64_C(0),t0);
return (t1);
return 0;
}
static W w_fn_vd_open(void){
W t0=w_fn_vd_part(wc[16]);
return (t0);
return 0;
}
static W w_fn_vd_finish(void){
W t0=sys_state(UINT64_C(1));
if(((W)(wi(t0)>wi(UINT64_C(0))))){
W t1=w_fn_vt_trace();
W v0=t1;
W t2=w_fn_vs_emit(v0,UINT64_C(1));
(void)(t2);
}
W t3=w_fn_vd_part(wc[17]);
(void)(t3);
W t4=sys_die(UINT64_C(0));
return (t4);
return 0;
}
static W w_fn_vd_literal(W v0){
W t0=w_fn_vd_open();
(void)(t0);
W t1=w_fn_vd_part(v0);
(void)(t1);
W t2=w_fn_vd_finish();
return (t2);
return 0;
}
static W w_fn_vd_index(W v0,W v1){
W t0=w_fn_vd_open();
(void)(t0);
W t1=w_fn_vd_part(wc[31]);
(void)(t1);
W t2=w_fn_vn_text(v0);
W t3=w_fn_vs_emit(t2,UINT64_C(1));
(void)(t3);
W t4=w_fn_vd_part(wc[32]);
(void)(t4);
W t5=w_fn_vn_text(v1);
W t6=w_fn_vs_emit(t5,UINT64_C(1));
(void)(t6);
W t7=w_fn_vd_finish();
return (t7);
return 0;
}
static W w_fn_vd_data(W v0,W v1,W v2){
W t0=w_fn_vd_open();
(void)(t0);
W t1=w_fn_vd_part(v0);
(void)(t1);
W t2=w_fn_v_size(v1);
W v3=t2;
W t3=w_fn_v_string(v1);
W t4; if(((W)(wi(v3)<wi(v2)))){
t4=v3;
}else{
t4=v2;
}
W t5=sys_emit(UINT64_C(1),t3,UINT64_C(32),t4);
(void)(t5);
W t6=w_fn_vd_finish();
return (t6);
return 0;
}
static W w_fn_vd_kind(W v0,W v1){
W t0=w_fn_vd_open();
(void)(t0);
W t1=w_fn_vd_part(v0);
(void)(t1);
W t2=w_fn_vn_kind(v1);
W t3=w_fn_vs_emit(t2,UINT64_C(1));
(void)(t3);
W t4=w_fn_vd_finish();
return (t4);
return 0;
}
static W w_fn_vf_unpack(W v0){
W t0=w_fn_v_literal(v0);
W v1=t0;
W t1=sys_free(v0);
(void)(t1);
return (v1);
return 0;
}
static W w_fn_vf_windows(void){
W t0=sys_file(UINT64_C(0),UINT64_C(0),UINT64_C(5));
return (t0);
return 0;
}
static W w_fn_vf_name(W v0){
W t0=w_fn_vs_valid(v0);
(void)(t0);
W t1=w_fn_v_size(v0);
W v1=t1;
W t2=!!(((W)(wi(v1)>wi(UINT64_C(0))))); if(t2){
W t3=sys_find(ws(v0,UINT64_C(2),1),UINT64_C(32),v1,UINT64_C(0),UINT64_C(0));
t2=!!(((W)(wi(t3)<wi(UINT64_C(0)))));
}
W t4=w_fn_v_must(t2,wc[33]);
(void)(t4);
return (ws(v0,UINT64_C(2),1));
return 0;
}
static W w_fn_vf_sep(W v0,W v1){
W t0=!!(((W)(v0==UINT64_C(47)))); if(!t0){
W t1=!!(v1); if(t1){
t1=!!(((W)(v0==UINT64_C(92))));
}
t0=!!(t1);
}
return (t0);
return 0;
}
static W w_fn_vf_root(W v0,W v1,W v2){
W t0=!!(v2); if(t0){
t0=!!(((W)(wi(v1)>wi(UINT64_C(1)))));
}
W t1=!!(t0); if(t1){
W t2=w_fn_v_byte(v0,UINT64_C(1));
t1=!!(((W)(t2==UINT64_C(58))));
}
if(t1){
W t3=!!(((W)(wi(v1)>wi(UINT64_C(2))))); if(t3){
W t4=w_fn_v_byte(v0,UINT64_C(2));
W t5=w_fn_vf_sep(t4,v2);
t3=!!(t5);
}
if(t3){
return (UINT64_C(3));
}
return (UINT64_C(2));
}
W t6=!!(((W)(wi(v1)>wi(UINT64_C(0))))); if(t6){
W t7=w_fn_v_byte(v0,UINT64_C(0));
W t8=w_fn_vf_sep(t7,v2);
t6=!!(t8);
}
if(t6){
W t9=!!(v2); if(t9){
t9=!!(((W)(wi(v1)>wi(UINT64_C(2)))));
}
W t10=!!(t9); if(t10){
W t11=w_fn_v_byte(v0,UINT64_C(1));
W t12=w_fn_vf_sep(t11,v2);
t10=!!(t12);
}
W t13=!!(t10); if(t13){
W t14=w_fn_v_byte(v0,UINT64_C(2));
W t15=w_fn_vf_sep(t14,v2);
t13=!!(((W)(!t15)));
}
if(t13){
W v3=UINT64_C(2);
for(;;){
W t16=!!(((W)(wi(v3)<wi(v1)))); if(t16){
W t17=w_fn_v_byte(v0,v3);
W t18=w_fn_vf_sep(t17,v2);
t16=!!(((W)(!t18)));
}
if(!(t16))break;
v3=((W)(v3+UINT64_C(1)));
}
if(((W)(wi(v3)<wi(v1)))){
v3=((W)(v3+UINT64_C(1)));
}
return (v3);
}
return (UINT64_C(1));
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vf_absolute(W v0,W v1){
W t0=w_fn_v_size(v0);
W t1=sys_file(ws(v0,UINT64_C(2),1),t0,UINT64_C(3));
W t2=w_fn_vf_unpack(t1);
W v2=t2;
if(v1){
return (v2);
}
W t3=w_fn_v_literal(wc[34]);
W v3=t3;
W t4=w_fn_v_share(v0);
W v4=t4;
W t5=w_fn_v_byte(v0,UINT64_C(0));
if(((W)(t5!=UINT64_C(47)))){
W t6=w_fn_v_drop(v4);
(void)(t6);
W t7=w_fn_v_cat(v2,v3);
W v5=t7;
W t8=w_fn_v_cat(v5,v0);
v4=t8;
W t9=w_fn_v_drop(v5);
(void)(t9);
}
W t10=w_fn_vs_split(v4,v3,UINT64_C(0),UINT64_C(0));
W v6=t10;
W t11=w_fn_v_list();
W v7=t11;
W v8=UINT64_C(0);
W t12=w_fn_v_size(v4);
W t13=w_fn_v_byte(v4,((W)(t12-UINT64_C(1))));
W v9=((W)(t13==UINT64_C(47)));
for(;;){
W t14=w_fn_v_size(v6);
if(!(((W)(wi(v8)<wi(t14)))))break;
W t15=w_fn_v_item(v6,v8);
W v10=t15;
v8=((W)(v8+UINT64_C(1)));
W t16=w_fn_v_size(v10);
if(((W)(!t16))){
continue;
}
W t17=w_fn_v_const_bytes(v10,wc[35]);
if(t17){
W t18=w_fn_v_size(v6);
if(((W)(v8==t18))){
v9=UINT64_C(1);
}
continue;
}
W t19=w_fn_v_const_bytes(v10,wc[36]);
if(t19){
W t20=w_fn_v_size(v7);
if(t20){
W t21=w_fn_v_pop(v7);
W t22=w_fn_v_drop(t21);
(void)(t22);
}
W t23=w_fn_v_size(v6);
if(((W)(v8==t23))){
v9=UINT64_C(1);
}
continue;
}
W t24=w_fn_v_add(v7,v10);
(void)(t24);
}
W t25=w_fn_vs_join(v7,v3);
W v11=t25;
W t26=w_fn_v_cat(v3,v11);
W v12=t26;
W t27=!!(v9); if(t27){
W t28=w_fn_v_size(v7);
t27=!!(t28);
}
if(t27){
W t29=w_fn_v_cat(v12,v3);
W v13=t29;
W t30=w_fn_v_drop(v12);
(void)(t30);
v12=v13;
}
W t31=w_fn_v_drop(v11);
(void)(t31);
W t32=w_fn_v_drop(v7);
(void)(t32);
W t33=w_fn_v_drop(v6);
(void)(t33);
W t34=w_fn_v_drop(v4);
(void)(t34);
W t35=w_fn_v_drop(v2);
(void)(t35);
W t36=w_fn_v_drop(v3);
(void)(t36);
return (v12);
return 0;
}
static W w_fn_vf_part(W v0,W v1){
W t0=w_fn_vf_name(v0);
W v2=t0;
W t1=w_fn_v_size(v0);
W v3=t1;
W t2=w_fn_v_string(v1);
(void)(t2);
W t3=w_fn_v_const_bytes(v1,wc[37]);
if(t3){
W t4=sys_file(v2,v3,UINT64_C(0));
W v4=t4;
if(((W)(v4==UINT64_C(1)))){
W t5=w_fn_v_literal(wc[38]);
return (t5);
}
if(((W)(v4==UINT64_C(2)))){
W t6=w_fn_v_literal(wc[39]);
return (t6);
}
if(((W)(v4==UINT64_C(3)))){
W t7=w_fn_v_literal(wc[40]);
return (t7);
}
W t8=w_fn_v_literal(wc[41]);
return (t8);
}
W t9=w_fn_v_const_bytes(v1,wc[42]);
if(t9){
W t10=sys_file(v2,v3,UINT64_C(1));
W t11=w_fn_v_int(t10);
return (t11);
}
W t12=w_fn_vf_windows();
W v5=t12;
W t13=w_fn_v_const_bytes(v1,wc[43]);
if(t13){
W t14=w_fn_vf_absolute(v0,v5);
return (t14);
}
W t15=w_fn_vf_root(v0,v3,v5);
W v6=t15;
W v7=v3;
for(;;){
W t16=!!(((W)(wi(v7)>wi(v6)))); if(t16){
W t17=w_fn_v_byte(v0,((W)(v7-UINT64_C(1))));
W t18=w_fn_vf_sep(t17,v5);
t16=!!(((W)(!t18)));
}
if(!(t16))break;
v7=((W)(v7-UINT64_C(1)));
}
W t19=w_fn_v_const_bytes(v1,wc[44]);
if(t19){
for(;;){
W t20=!!(((W)(wi(v7)>wi(v6)))); if(t20){
W t21=w_fn_v_byte(v0,((W)(v7-UINT64_C(1))));
W t22=w_fn_vf_sep(t21,v5);
t20=!!(t22);
}
if(!(t20))break;
v7=((W)(v7-UINT64_C(1)));
}
W t23=w_fn_v_copy(UINT64_C(4),v2,UINT64_C(32),v7);
return (t23);
}
W t24=w_fn_v_const_bytes(v1,wc[45]);
if(t24){
W t25=w_fn_v_copy(UINT64_C(4),v2,((W)(UINT64_C(32)+v7)),((W)(v3-v7)));
return (t25);
}
W t26=w_fn_v_const_bytes(v1,wc[46]);
W t27=w_fn_v_must(t26,wc[47]);
(void)(t27);
W v8=v3;
W t28=!!(((W)(((W)(v3-v7))==UINT64_C(2)))); if(t28){
W t29=w_fn_v_byte(v0,v7);
t28=!!(((W)(t29==UINT64_C(46))));
}
W t30=!!(t28); if(t30){
W t31=w_fn_v_byte(v0,((W)(v7+UINT64_C(1))));
t30=!!(((W)(t31==UINT64_C(46))));
}
if(((W)(!t30))){
W v9=v3;
for(;;){
if(!(((W)(wi(v9)>wi(((W)(v7+UINT64_C(1))))))))break;
v9=((W)(v9-UINT64_C(1)));
W t32=w_fn_v_byte(v0,v9);
if(((W)(t32==UINT64_C(46)))){
v8=v9;
break;
}
}
}
W t33=w_fn_v_copy(UINT64_C(4),v2,((W)(UINT64_C(32)+v7)),((W)(v8-v7)));
return (t33);
return 0;
}
static W w_fn_vf_entries(W v0){
W t0=w_fn_vf_name(v0);
W t1=w_fn_v_size(v0);
W t2=sys_dir(t0,t1);
W v1=t2;
W t3=sys_len(v1);
W v2=t3;
W t4=w_fn_v_list();
W v3=t4;
W v4=UINT64_C(0);
for(;;){
if(!(((W)(wi(v4)<wi(v2)))))break;
W t5=sys_find(v1,v4,((W)(v2-v4)),UINT64_C(0),UINT64_C(0));
W v5=t5;
W t6=w_fn_v_must(((W)(wi(v5)>wi(UINT64_C(0)))),wc[48]);
(void)(t6);
W t7=w_fn_v_copy(UINT64_C(4),v1,v4,v5);
W v6=t7;
W t8=w_fn_vs_valid(v6);
(void)(t8);
W t9=w_fn_v_take(v3,v6);
(void)(t9);
v4=((W)(((W)(v4+v5))+UINT64_C(1)));
}
W t10=sys_free(v1);
(void)(t10);
return (v3);
return 0;
}
static W w_fn_vf_read(W v0){
W t0=w_fn_vf_name(v0);
W v1=t0;
W t1=w_fn_v_size(v0);
W t2=sys_file(v1,t1,UINT64_C(0));
if(((W)(t2!=UINT64_C(1)))){
W t3=w_fn_v_size(v0);
W t4=w_fn_vd_data(wc[49],v0,t3);
(void)(t4);
}
W t5=w_fn_v_size(v0);
W t6=sys_open(v1,t5);
W t7=w_fn_vf_unpack(t6);
return (t7);
return 0;
}
static W w_fn_vf_memory(void){
W t0=sys_memory(UINT64_C(0));
W v0=t0;
W t1=w_fn_vn_min();
if(((W)(v0==t1))){
return (UINT64_C(0));
}
W t2=sys_memory(UINT64_C(1));
W v1=t2;
W t3=sys_cast(UINT64_C(0),UINT64_C(1073741824));
W v2=t3;
W t4=sys_cast(UINT64_C(0),v0);
W t5=sys_math(UINT64_C(47),t4,v2);
W t6=w_fn_vn_real(t5);
W v3=t6;
W v4=UINT64_C(0);
W t7=w_fn_vn_min();
if(((W)(v1!=t7))){
W t8=sys_cast(UINT64_C(0),v1);
W t9=sys_math(UINT64_C(47),t8,v2);
W t10=w_fn_vn_real(t9);
v4=t10;
}
W t11=w_fn_v_map();
W v5=t11;
W t12=w_fn_vm_field(v5,wc[50],v3);
(void)(t12);
W t13=w_fn_vm_field(v5,wc[51],v4);
(void)(t13);
W t14=w_fn_v_drop(v3);
(void)(t14);
W t15=w_fn_v_drop(v4);
(void)(t15);
return (v5);
return 0;
}
static W w_fn_v_map(void){
W t0=w_fn_v_new(UINT64_C(6),UINT64_C(0),UINT64_C(0),UINT64_C(0));
return (t0);
return 0;
}
static W w_fn_vm_key(W v0){
W t0=w_fn_v_string(v0);
W v1=t0;
W t1=sys_get(v1,UINT64_C(3));
W v2=t1;
W v3=ws(v2,UINT64_C(16),1);
if(v3){
return (((W)(v3-UINT64_C(1))));
}
W v4=UINT64_C(2166136261);
W v5=UINT64_C(0);
W t2=sys_get(v1,UINT64_C(2));
W v6=t2;
for(;;){
if(!(((W)(wi(v5)<wi(v6)))))break;
W t3=sys_byte(v1,((W)(UINT64_C(32)+v5)));
v4=((W)(((W)(((W)(v4^t3))*UINT64_C(16777619)))&UINT64_C(4294967295)));
v5=((W)(v5+UINT64_C(1)));
}
W t4=sys_put(v1,UINT64_C(3),((W)(ws(((W)(v4+UINT64_C(1))),UINT64_C(16),0)|((W)(v2&UINT64_C(65535))))));
(void)(t4);
return (v4);
return 0;
}
static W w_fn_vm_same(W v0,W v1){
if(((W)(v0==v1))){
return (UINT64_C(1));
}
W t0=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(2));
W v2=t0;
W t1=sys_get(ws(v1,UINT64_C(2),1),UINT64_C(2));
W t2=!!(((W)(v2==t1))); if(t2){
W t3=sys_compare(ws(v0,UINT64_C(2),1),UINT64_C(32),ws(v1,UINT64_C(2),1),UINT64_C(32),v2);
t2=!!(((W)(t3==UINT64_C(0))));
}
return (t2);
return 0;
}
static W w_fn_vm_seek(W v0,W v1,W v2){
W t0=sys_len(v1);
W v3=((W)(ws(t0,UINT64_C(3),1)-UINT64_C(1)));
W t1=w_fn_vm_key(v2);
W v4=((W)(t1&v3));
for(;;){
if(!(UINT64_C(1)))break;
W t2=sys_get(v1,v4);
W v5=t2;
W t3=!!(((W)(v5==UINT64_C(0)))); if(!t3){
W t4=w_fn_v_item(v0,((W)(UINT64_C(2)*((W)(v5-UINT64_C(1))))));
W t5=w_fn_vm_same(t4,v2);
t3=!!(t5);
}
if(t3){
return (v4);
}
v4=((W)(((W)(v4+UINT64_C(1)))&v3));
}
return 0;
}
static W w_fn_vm_index(W v0,W v1){
W t0=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(3));
W v2=t0;
W t1=w_fn_v_check(v1,UINT64_C(4));
(void)(t1);
if(((W)(!v2))){
return ((UINT64_C(0)-UINT64_C(1)));
}
W t2=w_fn_vm_seek(v0,v2,v1);
W t3=sys_get(v2,t2);
return (((W)(t3-UINT64_C(1))));
return 0;
}
static W w_fn_vm_rebuild(W v0,W v1){
W v2=ws(v0,UINT64_C(2),1);
W t0=sys_get(v2,UINT64_C(3));
W v3=t0;
if(v3){
W t1=sys_free(v3);
(void)(t1);
}
W t2=sys_new(((W)(v1*UINT64_C(8))));
v3=t2;
W t3=sys_put(v2,UINT64_C(3),v3);
(void)(t3);
W v4=UINT64_C(0);
W t4=sys_get(v2,UINT64_C(2));
W v5=t4;
for(;;){
if(!(((W)(wi(v4)<wi(v5)))))break;
W t5=w_fn_v_item(v0,((W)(UINT64_C(2)*v4)));
W t6=w_fn_vm_seek(v0,v3,t5);
W v6=t6;
W t7=sys_put(v3,v6,((W)(v4+UINT64_C(1))));
(void)(t7);
v4=((W)(v4+UINT64_C(1)));
}
return (v3);
return 0;
}
static W w_fn_vm_set(W v0,W v1,W v2,W v3){
W t0=w_fn_v_check(v0,UINT64_C(6));
(void)(t0);
W t1=w_fn_v_check(v1,UINT64_C(4));
(void)(t1);
W v4=ws(v0,UINT64_C(2),1);
W t2=sys_get(v4,UINT64_C(2));
W v5=t2;
W t3=sys_get(v4,UINT64_C(3));
W v6=t3;
if(((W)(!v6))){
W t4=w_fn_vm_rebuild(v0,UINT64_C(8));
v6=t4;
}
W t5=w_fn_vm_seek(v0,v6,v1);
W v7=t5;
W t6=sys_get(v6,v7);
W v8=t6;
if(v8){
if(v3){
W t7=w_fn_v_size(v1);
W t8=w_fn_vd_data(wc[52],v1,t7);
(void)(t8);
}
W t9=w_fn_v_set_item(v0,((W)(((W)(UINT64_C(2)*v8))-UINT64_C(1))),v2);
(void)(t9);
return (UINT64_C(0));
}
W t10=w_fn_v_must(((W)(wi(v5)<wi(UINT64_C(1048576)))),wc[53]);
(void)(t10);
W t11=sys_len(v6);
if(((W)(wi(((W)(UINT64_C(2)*v5)))>=wi(ws(t11,UINT64_C(3),1))))){
W t12=sys_len(v6);
W t13=w_fn_vm_rebuild(v0,wd(t12,UINT64_C(4),0));
v6=t13;
W t14=w_fn_vm_seek(v0,v6,v1);
v7=t14;
}
W t15=w_fn_v_room(v4,((W)(((W)(v5+UINT64_C(1)))*UINT64_C(16))));
(void)(t15);
W t16=sys_put(v6,v7,((W)(v5+UINT64_C(1))));
(void)(t16);
W t17=w_fn_v_share(v1);
W t18=sys_put(v4,((W)(UINT64_C(4)+((W)(v5*UINT64_C(2))))),t17);
(void)(t18);
W t19=w_fn_v_share(v2);
W t20=sys_put(v4,((W)(UINT64_C(5)+((W)(v5*UINT64_C(2))))),t19);
(void)(t20);
W t21=sys_put(v4,UINT64_C(2),((W)(v5+UINT64_C(1))));
(void)(t21);
return (UINT64_C(0));
return 0;
}
static W w_fn_vm_del(W v0,W v1){
W t0=w_fn_v_check(v0,UINT64_C(6));
(void)(t0);
W t1=w_fn_vm_index(v0,v1);
W v2=t1;
if(((W)(wi(v2)<wi(UINT64_C(0))))){
return (UINT64_C(0));
}
W v3=ws(v0,UINT64_C(2),1);
W t2=w_fn_v_size(v0);
W v4=t2;
W t3=w_fn_v_item(v0,((W)(v2*UINT64_C(2))));
W t4=w_fn_v_drop(t3);
(void)(t4);
W t5=w_fn_v_item(v0,((W)(((W)(v2*UINT64_C(2)))+UINT64_C(1))));
W t6=w_fn_v_drop(t5);
(void)(t6);
W t7=sys_move(v3,((W)(UINT64_C(32)+((W)(v2*UINT64_C(16))))),v3,((W)(UINT64_C(48)+((W)(v2*UINT64_C(16))))),((W)(UINT64_C(16)*((W)(((W)(v4-v2))-UINT64_C(1))))));
(void)(t7);
W t8=sys_put(v3,UINT64_C(2),((W)(v4-UINT64_C(1))));
(void)(t8);
W t9=sys_get(v3,UINT64_C(3));
W t10=sys_len(t9);
W t11=w_fn_vm_rebuild(v0,wd(t10,UINT64_C(8),0));
(void)(t11);
return (UINT64_C(1));
return 0;
}
static W w_fn_vm_keys(W v0){
W t0=w_fn_v_check(v0,UINT64_C(6));
(void)(t0);
W t1=w_fn_v_size(v0);
W v1=t1;
W t2=w_fn_v_reserve(v1);
W v2=t2;
W v3=UINT64_C(0);
for(;;){
if(!(((W)(wi(v3)<wi(v1)))))break;
W t3=w_fn_v_item(v0,((W)(v3*UINT64_C(2))));
W t4=w_fn_v_add(v2,t3);
(void)(t4);
v3=((W)(v3+UINT64_C(1)));
}
return (v2);
return 0;
}
static W w_fn_vm_field(W v0,W v1,W v2){
W t0=w_fn_v_literal(v1);
W v3=t0;
W t1=w_fn_vm_set(v0,v3,v2,UINT64_C(1));
(void)(t1);
W t2=w_fn_v_drop(v3);
(void)(t2);
return (UINT64_C(0));
return 0;
}
static W w_fn_v_eq(W v0,W v1,W v2){
W t0=w_fn_v_tag(v0);
W v3=t0;
W t1=w_fn_v_tag(v1);
if(((W)(v3!=t1))){
return (UINT64_C(0));
}
W t2=w_fn_v_must(((W)(wi(v2)<=wi(UINT64_C(160)))),wc[54]);
(void)(t2);
if(((W)(v0==v1))){
return (UINT64_C(1));
}
if(((W)(v3==UINT64_C(3)))){
W t3=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(3));
W t4=sys_get(ws(v1,UINT64_C(2),1),UINT64_C(3));
W t5=!!(((W)(t3==t4))); if(!t5){
W t6=w_fn_v_truth(v0);
W t7=!!(((W)(!t6))); if(t7){
W t8=w_fn_v_truth(v1);
t7=!!(((W)(!t8)));
}
t5=!!(t7);
}
return (t5);
}
if(((W)(v3==UINT64_C(2)))){
W t9=w_fn_v_number(v0);
W t10=w_fn_v_number(v1);
return (((W)(t9==t10)));
}
if(((W)(wi(v3)<wi(UINT64_C(2))))){
return (UINT64_C(0));
}
W t11=w_fn_v_size(v0);
W v4=t11;
W t12=w_fn_v_size(v1);
if(((W)(v4!=t12))){
return (UINT64_C(0));
}
W t13=!!(((W)(v3==UINT64_C(4)))); if(!t13){
t13=!!(((W)(v3==UINT64_C(7))));
}
if(t13){
W t14=w_fn_vm_same(v0,v1);
return (t14);
}
W v5=UINT64_C(0);
for(;;){
if(!(((W)(wi(v5)<wi(v4)))))break;
W v6=v5;
W v7=v5;
if(((W)(v3==UINT64_C(6)))){
W t15=w_fn_v_item(v0,((W)(v5*UINT64_C(2))));
W t16=w_fn_vm_index(v1,t15);
W v8=t16;
if(((W)(wi(v8)<wi(UINT64_C(0))))){
return (UINT64_C(0));
}
v6=((W)(((W)(UINT64_C(2)*v5))+UINT64_C(1)));
v7=((W)(((W)(UINT64_C(2)*v8))+UINT64_C(1)));
}
W t17=w_fn_v_item(v0,v6);
W t18=w_fn_v_item(v1,v7);
W t19=w_fn_v_eq(t17,t18,((W)(v2+UINT64_C(1))));
if(((W)(!t19))){
return (UINT64_C(0));
}
v5=((W)(v5+UINT64_C(1)));
}
return (UINT64_C(1));
return 0;
}
static W w_fn_v_at(W v0,W v1,W v2,W v3){
W t0=w_fn_v_tag(v0);
W v4=t0;
if(((W)(v4==UINT64_C(6)))){
W t1=w_fn_vm_index(v0,v1);
W v5=t1;
if(((W)(wi(v5)<wi(UINT64_C(0))))){
if(v2){
W t2=w_fn_v_share(v3);
return (t2);
}
W t3=w_fn_vd_data(wc[55],v1,UINT64_C(150));
(void)(t3);
}
W t4=w_fn_v_item(v0,((W)(((W)(v5*UINT64_C(2)))+UINT64_C(1))));
W t5=w_fn_v_share(t4);
return (t5);
}
W t6=w_fn_v_size(v0);
W v6=t6;
W t7=w_fn_v_number(v1);
W v7=t7;
W t8=!!(v2); if(t8){
t8=!!(((W)(v4==UINT64_C(5))));
}
W t9=!!(t8); if(t9){
W t10=!!(((W)(wi(v7)>=wi(v6)))); if(!t10){
t10=!!(((W)(wi(v7)<wi((UINT64_C(0)-v6)))));
}
t9=!!(t10);
}
if(t9){
W t11=w_fn_v_share(v3);
return (t11);
}
W t12=w_fn_v_offset(v7,v6,UINT64_C(0));
v7=t12;
if(((W)(v4==UINT64_C(5)))){
W t13=w_fn_v_item(v0,v7);
W t14=w_fn_v_share(t13);
return (t14);
}
if(((W)(v4==UINT64_C(4)))){
W t15=sys_state(UINT64_C(9));
W v8=t15;
if(v8){
W t16=w_fn_v_byte(v0,v7);
W t17=sys_get(v8,t16);
W t18=w_fn_v_share(t17);
return (t18);
}
W t19=w_fn_v_copy(UINT64_C(4),ws(v0,UINT64_C(2),1),((W)(UINT64_C(32)+v7)),UINT64_C(1));
return (t19);
}
if(((W)(v4==UINT64_C(7)))){
W t20=w_fn_v_byte(v0,v7);
W t21=w_fn_v_int(t20);
return (t21);
}
W t22=w_fn_vd_literal(wc[56]);
return (t22);
return 0;
}
static W w_fn_v_set(W v0,W v1,W v2){
W t0=w_fn_v_tag(v0);
W v3=t0;
if(((W)(v3==UINT64_C(6)))){
W t1=w_fn_vm_set(v0,v1,v2,UINT64_C(0));
return (t1);
}
W t2=w_fn_v_number(v1);
W t3=w_fn_v_size(v0);
W t4=w_fn_v_offset(t2,t3,UINT64_C(0));
W v4=t4;
if(((W)(v3==UINT64_C(5)))){
W t5=w_fn_v_set_item(v0,v4,v2);
return (t5);
}
if(((W)(v3==UINT64_C(7)))){
W t6=w_fn_v_number(v2);
W t7=w_fn_v_store(v0,v4,t6);
return (t7);
}
W t8=w_fn_vd_literal(wc[57]);
return (t8);
return 0;
}
static W w_fn_vn_min(void){
return (ws(UINT64_C(1),UINT64_C(63),0));
return 0;
}
static W w_fn_vn_max(void){
return (((W)(ws(UINT64_C(1),UINT64_C(63),0)-UINT64_C(1))));
return 0;
}
static W w_fn_vn_overflow(void){
W t0=w_fn_vd_literal(wc[58]);
return (t0);
return 0;
}
static W w_fn_vn_checked(W v0,W v1,W v2){
if(((W)(v2==UINT64_C(43)))){
W v3=((W)(v0+v1));
if(((W)(wi(((W)(((W)(v3^v0))&((W)(v3^v1)))))<wi(UINT64_C(0))))){
W t0=w_fn_vn_overflow();
return (t0);
}
return (v3);
}
if(((W)(v2==UINT64_C(45)))){
W v4=((W)(v0-v1));
if(((W)(wi(((W)(((W)(v0^v1))&((W)(v0^v4)))))<wi(UINT64_C(0))))){
W t1=w_fn_vn_overflow();
return (t1);
}
return (v4);
}
if(((W)(v2==UINT64_C(42)))){
W t2=!!(((W)(!v0))); if(!t2){
t2=!!(((W)(!v1)));
}
if(t2){
return (UINT64_C(0));
}
W v5=((W)(v0*v1));
W t3=w_fn_vn_min();
W t4=!!(((W)(v5==t3))); if(t4){
t4=!!(((W)(v1==(UINT64_C(0)-UINT64_C(1)))));
}
W t5=!!(t4); if(!t5){
t5=!!(((W)(wd(v5,v1,0)!=v0)));
}
if(t5){
W t6=w_fn_vn_overflow();
return (t6);
}
return (v5);
}
W t7=!!(((W)(v2==UINT64_C(47)))); if(!t7){
t7=!!(((W)(v2==UINT64_C(37))));
}
if(t7){
if(((W)(v1==UINT64_C(0)))){
W t8=w_fn_vd_literal(wc[59]);
return (t8);
}
W t9=w_fn_vn_min();
W t10=!!(((W)(v0==t9))); if(t10){
t10=!!(((W)(v1==(UINT64_C(0)-UINT64_C(1)))));
}
if(t10){
W t11=w_fn_vn_overflow();
return (t11);
}
if(((W)(v2==UINT64_C(47)))){
return (wd(v0,v1,0));
}
return (wd(v0,v1,1));
}
if(((W)(v2==UINT64_C(38)))){
return (((W)(v0&v1)));
}
if(((W)(v2==UINT64_C(124)))){
return (((W)(v0|v1)));
}
if(((W)(v2==UINT64_C(94)))){
return (((W)(v0^v1)));
}
W t12=!!(((W)(v2==UINT64_C(60)))); if(!t12){
t12=!!(((W)(v2==UINT64_C(62))));
}
if(t12){
W t13=!!(((W)(wi(v1)>=wi(UINT64_C(0))))); if(t13){
t13=!!(((W)(wi(v1)<=wi(UINT64_C(63)))));
}
W t14=w_fn_v_must(t13,wc[60]);
(void)(t14);
if(((W)(v2==UINT64_C(60)))){
return (ws(v0,v1,0));
}
return (ws(v0,v1,1));
}
W t15=w_fn_vd_literal(wc[61]);
return (t15);
return 0;
}
static W w_fn_vn_read4(W v0,W v1,W v2){
W v3=((W)(v1&UINT64_C(7)));
W t0=!!(((W)(wi(v3)<=wi(UINT64_C(4))))); if(t0){
t0=!!(((W)(wi(((W)(v2-v1)))>=wi(((W)(UINT64_C(8)-v3))))));
}
if(t0){
W t1=sys_get(ws(v0,UINT64_C(2),1),((W)(UINT64_C(4)+ws(v1,UINT64_C(3),1))));
return (((W)(ws(t1,((W)(v3*UINT64_C(8))),1)&UINT64_C(4294967295))));
}
W t2=w_fn_v_byte(v0,v1);
W t3=w_fn_v_byte(v0,((W)(v1+UINT64_C(1))));
W t4=w_fn_v_byte(v0,((W)(v1+UINT64_C(2))));
W t5=w_fn_v_byte(v0,((W)(v1+UINT64_C(3))));
return (((W)(((W)(((W)(t2|ws(t3,UINT64_C(8),0)))|ws(t4,UINT64_C(16),0)))|ws(t5,UINT64_C(24),0))));
return 0;
}
static W w_fn_vn_non_dec4(W v0){
return (((W)(((W)(v0|((W)(v0+UINT64_C(101058054)))))&UINT64_C(4042322160))));
return 0;
}
static W w_fn_vn_dec4(W v0){
W v1=((W)(v0^UINT64_C(808464432)));
W t0=w_fn_vn_non_dec4(v1);
if(t0){
return ((UINT64_C(0)-UINT64_C(1)));
}
W v2=((W)(ws(((W)(v1*UINT64_C(2561))),UINT64_C(8),1)&UINT64_C(16711935)));
return (((W)(ws(((W)(v2*UINT64_C(6553601))),UINT64_C(16),1)&UINT64_C(65535))));
return 0;
}
static W w_fn_vn_non_hex4(W v0){
W v1=((W)(v0&UINT64_C(2139062143)));
W v2=((W)(v1|UINT64_C(538976288)));
W v3=((W)(((W)(v1+UINT64_C(1347440720)))&((W)(~((W)(v1+UINT64_C(1179010630)))))));
W v4=((W)(((W)(v2+UINT64_C(522133279)))&((W)(~((W)(v2+UINT64_C(421075225)))))));
return (((W)(((W)(((W)(((W)(v3|v4))&((W)(~v0))))&UINT64_C(2155905152)))^UINT64_C(2155905152))));
return 0;
}
static W w_fn_vn_hex4(W v0){
W t0=w_fn_vn_non_hex4(v0);
if(t0){
return ((UINT64_C(0)-UINT64_C(1)));
}
W v1=((W)(((W)(v0&UINT64_C(252645135)))+((W)(ws(((W)(v0&UINT64_C(1077952576))),UINT64_C(6),1)*UINT64_C(9)))));
W v2=((W)(((W)(ws(v1,UINT64_C(4),0)+ws(v1,UINT64_C(8),1)))&UINT64_C(16711935)));
return (((W)(((W)(ws(v2,UINT64_C(8),0)|ws(v2,UINT64_C(16),1)))&UINT64_C(65535))));
return 0;
}
static W w_fn_vn_bcd4(W v0){
W v1=ws(((W)(v0*UINT64_C(5243))),UINT64_C(19),1);
W v2=((W)(ws(v0,UINT64_C(16),0)-((W)(v1*UINT64_C(6553599)))));
W v3=((W)(ws(((W)(v2*UINT64_C(103))),UINT64_C(10),1)&UINT64_C(983055)));
return (((W)(((W)(ws(v2,UINT64_C(8),0)-((W)(v3*UINT64_C(2559)))))&UINT64_C(4294967295))));
return 0;
}
static W w_fn_vn_ascii4(W v0){
W t0=w_fn_vn_bcd4(v0);
return (((W)(t0+UINT64_C(808464432))));
return 0;
}
static W w_fn_vn_parse(W v0,W v1){
W t0=!!(((W)(wi(v1)>=wi(UINT64_C(2))))); if(t0){
t0=!!(((W)(wi(v1)<=wi(UINT64_C(36)))));
}
W t1=w_fn_v_must(t0,wc[62]);
(void)(t1);
W t2=w_fn_v_string(v0);
(void)(t2);
W t3=w_fn_v_size(v0);
W v2=t3;
W t4=!!(v2); if(t4){
W t5=w_fn_v_byte(v0,UINT64_C(0));
t4=!!(((W)(t5==UINT64_C(45))));
}
W v3=t4;
W t6; if(v3){
t6=UINT64_C(1);
}else{
t6=UINT64_C(0);
}
W v4=t6;
W t7=w_fn_v_must(((W)(wi(v4)<wi(v2))),wc[63]);
(void)(t7);
W t8; if(v3){
W t9=w_fn_vn_min();
t8=t9;
}else{
W t10=w_fn_vn_max();
t8=(UINT64_C(0)-t10);
}
W v5=t8;
W v6=UINT64_C(0);
W t11=!!(((W)(wi(((W)(v2-v4)))>=wi(UINT64_C(4))))); if(t11){
W t12=!!(((W)(v1==UINT64_C(10)))); if(!t12){
t12=!!(((W)(v1==UINT64_C(16))));
}
t11=!!(t12);
}
if(t11){
W t13; if(((W)(v1==UINT64_C(10)))){
t13=UINT64_C(10000);
}else{
t13=UINT64_C(65536);
}
W v7=t13;
W v8=wd(v5,v7,0);
W v9=(UINT64_C(0)-wd(v5,v7,1));
for(;;){
if(!(((W)(wi(((W)(v2-v4)))>=wi(UINT64_C(4))))))break;
W t14=w_fn_vn_read4(v0,v4,v2);
W v10=t14;
W t15; if(((W)(v1==UINT64_C(10)))){
W t16=w_fn_vn_dec4(v10);
t15=t16;
}else{
W t17=w_fn_vn_hex4(v10);
t15=t17;
}
W v11=t15;
W t18=!!(((W)(wi(v11)>=wi(UINT64_C(0))))); if(t18){
t18=!!(((W)(wi(v6)>=wi(v8))));
}
W t19=!!(t18); if(t19){
W t20=!!(((W)(v6!=v8))); if(!t20){
t20=!!(((W)(wi(v11)<=wi(v9))));
}
t19=!!(t20);
}
W t21=w_fn_v_must(t19,wc[63]);
(void)(t21);
v6=((W)(((W)(v6*v7))-v11));
v4=((W)(v4+UINT64_C(4)));
}
}
W v12=wd(v5,v1,0);
W v13=(UINT64_C(0)-wd(v5,v1,1));
for(;;){
if(!(((W)(wi(v4)<wi(v2)))))break;
W t22=w_fn_v_byte(v0,v4);
W v14=t22;
W v15=(UINT64_C(0)-UINT64_C(1));
W t23=!!(((W)(wi(v14)>=wi(UINT64_C(48))))); if(t23){
t23=!!(((W)(wi(v14)<=wi(UINT64_C(57)))));
}
if(t23){
v15=((W)(v14-UINT64_C(48)));
}else{
W t24=!!(((W)(wi(v14)>=wi(UINT64_C(65))))); if(t24){
t24=!!(((W)(wi(v14)<=wi(UINT64_C(90)))));
}
if(t24){
v15=((W)(v14-UINT64_C(55)));
}else{
W t25=!!(((W)(wi(v14)>=wi(UINT64_C(97))))); if(t25){
t25=!!(((W)(wi(v14)<=wi(UINT64_C(122)))));
}
if(t25){
v15=((W)(v14-UINT64_C(87)));
}
}
}
W t26=!!(((W)(wi(v15)>=wi(UINT64_C(0))))); if(t26){
t26=!!(((W)(wi(v15)<wi(v1))));
}
W t27=!!(t26); if(t27){
t27=!!(((W)(wi(v6)>=wi(v12))));
}
W t28=!!(t27); if(t28){
W t29=!!(((W)(v6!=v12))); if(!t29){
t29=!!(((W)(wi(v15)<=wi(v13))));
}
t28=!!(t29);
}
W t30=w_fn_v_must(t28,wc[63]);
(void)(t30);
v6=((W)(((W)(v6*v1))-v15));
v4=((W)(v4+UINT64_C(1)));
}
W t31; if(v3){
t31=v6;
}else{
t31=(UINT64_C(0)-v6);
}
return (t31);
return 0;
}
static W w_fn_vn_text(W v0){
W v1=((W)(wi(v0)<wi(UINT64_C(0))));
W t0; if(v1){
t0=v0;
}else{
t0=(UINT64_C(0)-v0);
}
W v2=t0;
W v3=UINT64_C(1);
W v4=v2;
for(;;){
if(!(((W)(wi(v4)<=wi((UINT64_C(0)-UINT64_C(10000)))))))break;
v4=wd(v4,UINT64_C(10000),0);
v3=((W)(v3+UINT64_C(4)));
}
for(;;){
if(!(((W)(wi(v4)<=wi((UINT64_C(0)-UINT64_C(10)))))))break;
v4=wd(v4,UINT64_C(10),0);
v3=((W)(v3+UINT64_C(1)));
}
if(v1){
v3=((W)(v3+UINT64_C(1)));
}
W t1=w_fn_v_block(UINT64_C(4),v3);
W v5=t1;
W t2; if(v1){
t2=UINT64_C(1);
}else{
t2=UINT64_C(0);
}
W v6=t2;
for(;;){
if(!(((W)(wi(((W)(v3-v6)))>=wi(UINT64_C(4))))))break;
W t3=w_fn_vn_ascii4((UINT64_C(0)-wd(v2,UINT64_C(10000),1)));
W v7=t3;
v2=wd(v2,UINT64_C(10000),0);
v3=((W)(v3-UINT64_C(4)));
W t4=w_fn_v_store(v5,v3,((W)(v7&UINT64_C(255))));
(void)(t4);
W t5=w_fn_v_store(v5,((W)(v3+UINT64_C(1))),((W)(ws(v7,UINT64_C(8),1)&UINT64_C(255))));
(void)(t5);
W t6=w_fn_v_store(v5,((W)(v3+UINT64_C(2))),((W)(ws(v7,UINT64_C(16),1)&UINT64_C(255))));
(void)(t6);
W t7=w_fn_v_store(v5,((W)(v3+UINT64_C(3))),ws(v7,UINT64_C(24),1));
(void)(t7);
}
for(;;){
if(!(((W)(wi(v3)>wi(v6)))))break;
v3=((W)(v3-UINT64_C(1)));
W t8=w_fn_v_store(v5,v3,((W)(UINT64_C(48)-wd(v2,UINT64_C(10),1))));
(void)(t8);
v2=wd(v2,UINT64_C(10),0);
if(((W)(!v2))){
break;
}
}
if(v1){
W t9=w_fn_v_store(v5,UINT64_C(0),UINT64_C(45));
(void)(t9);
}
return (v5);
return 0;
}
static W w_fn_vn_real(W v0){
W t0=w_fn_v_new(UINT64_C(3),UINT64_C(0),v0,UINT64_C(0));
return (t0);
return 0;
}
static W w_fn_vn_bits(W v0){
W t0=w_fn_v_tag(v0);
if(((W)(t0==UINT64_C(3)))){
W t1=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(3));
return (t1);
}
W t2=w_fn_v_number(v0);
W t3=sys_cast(UINT64_C(0),t2);
return (t3);
return 0;
}
static W w_fn_vn_decimal(W v0){
W t0=w_fn_v_string(v0);
(void)(t0);
W t1=w_fn_v_size(v0);
W t2=w_fn_vfp_read(ws(v0,UINT64_C(2),1),UINT64_C(32),t1);
W v1=t2;
W t3=w_fn_v_must(((W)(v1!=(UINT64_C(0)-UINT64_C(1)))),wc[64]);
(void)(t3);
W t4=w_fn_vn_real(v1);
return (t4);
return 0;
}
static W w_fn_vn_format(W v0){
W t0=w_fn_vfp_digits(v0);
W v1=t0;
W t1=sys_byte(v1,UINT64_C(0));
W v2=((W)(t1==UINT64_C(45)));
W t2=sys_len(v1);
W t3=sys_find(v1,UINT64_C(0),t2,UINT64_C(101),UINT64_C(0));
W v3=t3;
W v4=((W)(v3-v2));
if(((W)(wi(v4)>wi(UINT64_C(1))))){
v4=((W)(v4-UINT64_C(1)));
}
W t4=!!(((W)(wi(v3)>wi(UINT64_C(0))))); if(t4){
W t5=sys_len(v1);
t4=!!(((W)(wi(((W)(v3+UINT64_C(2))))<wi(t5))));
}
W t6=w_fn_v_must(t4,wc[65]);
(void)(t6);
W v5=UINT64_C(0);
W v6=((W)(v3+UINT64_C(2)));
for(;;){
W t7=sys_len(v1);
if(!(((W)(wi(v6)<wi(t7)))))break;
W t8=sys_byte(v1,v6);
v5=((W)(((W)(((W)(v5*UINT64_C(10)))+t8))-UINT64_C(48)));
v6=((W)(v6+UINT64_C(1)));
}
W t9=sys_byte(v1,((W)(v3+UINT64_C(1))));
if(((W)(t9==UINT64_C(45)))){
v5=(UINT64_C(0)-v5);
}
W t10=w_fn_v_block(UINT64_C(7),UINT64_C(0));
W v7=t10;
W t11=!!(((W)(wi(v5)<wi((UINT64_C(0)-UINT64_C(4)))))); if(!t11){
t11=!!(((W)(wi(v5)>=wi(UINT64_C(16)))));
}
if(t11){
W t12=w_fn_v_append_bytes(v7,v1,UINT64_C(0),((W)(v3+UINT64_C(2))));
(void)(t12);
v6=((W)(v3+UINT64_C(2)));
for(;;){
W t13=sys_len(v1);
W t14=!!(((W)(wi(((W)(v6+UINT64_C(2))))<wi(t13)))); if(t14){
W t15=sys_byte(v1,v6);
t14=!!(((W)(t15==UINT64_C(48))));
}
if(!(t14))break;
v6=((W)(v6+UINT64_C(1)));
}
W t16=sys_len(v1);
W t17=w_fn_v_append_bytes(v7,v1,v6,((W)(t16-v6)));
(void)(t17);
}else{
if(v2){
W t18=w_fn_v_append_byte(v7,UINT64_C(45));
(void)(t18);
}
if(((W)(wi(v5)<wi(UINT64_C(0))))){
W t19=w_fn_v_append_byte(v7,UINT64_C(48));
(void)(t19);
W t20=w_fn_v_append_byte(v7,UINT64_C(46));
(void)(t20);
v6=(UINT64_C(0)-UINT64_C(1));
for(;;){
if(!(((W)(wi(v6)>wi(v5)))))break;
W t21=w_fn_v_append_byte(v7,UINT64_C(48));
(void)(t21);
v6=((W)(v6-UINT64_C(1)));
}
}
W v8=UINT64_C(0);
for(;;){
if(!(((W)(wi(v8)<wi(v4)))))break;
W t22=!!(((W)(wi(v8)>wi(UINT64_C(0))))); if(t22){
t22=!!(((W)(v8==((W)(v5+UINT64_C(1))))));
}
if(t22){
W t23=w_fn_v_append_byte(v7,UINT64_C(46));
(void)(t23);
}
W t24; if(v2){
t24=UINT64_C(1);
}else{
t24=UINT64_C(0);
}
W v9=t24;
if(v8){
v9=((W)(((W)(v9+v8))+UINT64_C(1)));
}
W t25=sys_byte(v1,v9);
W t26=w_fn_v_append_byte(v7,t25);
(void)(t26);
v8=((W)(v8+UINT64_C(1)));
}
if(((W)(wi(((W)(v5+UINT64_C(1))))>=wi(v4)))){
for(;;){
if(!(((W)(wi(v8)<wi(((W)(v5+UINT64_C(1))))))))break;
W t27=w_fn_v_append_byte(v7,UINT64_C(48));
(void)(t27);
v8=((W)(v8+UINT64_C(1)));
}
W t28=w_fn_v_append_byte(v7,UINT64_C(46));
(void)(t28);
W t29=w_fn_v_append_byte(v7,UINT64_C(48));
(void)(t29);
}
}
W t30=sys_free(v1);
(void)(t30);
W t31=sys_put(ws(v7,UINT64_C(2),1),UINT64_C(0),UINT64_C(4));
(void)(t31);
return (v7);
return 0;
}
static W w_fn_vn_kind(W v0){
W t0=w_fn_v_tag(v0);
W v1=t0;
if(((W)(v1==UINT64_C(0)))){
W t1=w_fn_v_literal(wc[66]);
return (t1);
}
if(((W)(v1==UINT64_C(1)))){
W t2=w_fn_v_literal(wc[67]);
return (t2);
}
if(((W)(v1==UINT64_C(2)))){
W t3=w_fn_v_literal(wc[68]);
return (t3);
}
if(((W)(v1==UINT64_C(3)))){
W t4=w_fn_v_literal(wc[69]);
return (t4);
}
if(((W)(v1==UINT64_C(4)))){
W t5=w_fn_v_literal(wc[70]);
return (t5);
}
if(((W)(v1==UINT64_C(5)))){
W t6=w_fn_v_literal(wc[71]);
return (t6);
}
if(((W)(v1==UINT64_C(6)))){
W t7=w_fn_v_literal(wc[72]);
return (t7);
}
W t8=w_fn_v_literal(wc[73]);
return (t8);
return 0;
}
static W w_fn_vn_scalar(W v0){
W t0=w_fn_v_tag(v0);
W v1=t0;
if(((W)(v1==UINT64_C(4)))){
W t1=w_fn_v_share(v0);
return (t1);
}
if(((W)(v1==UINT64_C(2)))){
W t2=w_fn_v_number(v0);
W t3=w_fn_vn_text(t2);
return (t3);
}
if(((W)(v1==UINT64_C(0)))){
W t4=w_fn_v_literal(wc[66]);
return (t4);
}
if(((W)(v1==UINT64_C(3)))){
W t5=w_fn_vn_bits(v0);
W t6=w_fn_vn_format(t5);
return (t6);
}
if(((W)(v0==UINT64_C(1)))){
W t7=w_fn_v_literal(wc[74]);
return (t7);
}
if(((W)(v0==UINT64_C(2)))){
W t8=w_fn_v_literal(wc[75]);
return (t8);
}
W t9=w_fn_vd_literal(wc[76]);
return (t9);
return 0;
}
static W w_fn_vh_primitives(void){
W t0=w_fn_v_map();
W v0=t0;
W t1=w_fn_v_int(UINT64_C(1));
W t2=w_fn_vm_field(v0,wc[37],t1);
(void)(t2);
W t3=w_fn_v_int(UINT64_C(1));
W t4=w_fn_vm_field(v0,wc[77],t3);
(void)(t4);
W t5=w_fn_v_int(UINT64_C(1));
W t6=w_fn_vm_field(v0,wc[78],t5);
(void)(t6);
W t7=w_fn_v_int(UINT64_C(1));
W t8=w_fn_vm_field(v0,wc[79],t7);
(void)(t8);
W t9=w_fn_v_int(UINT64_C(1));
W t10=w_fn_vm_field(v0,wc[80],t9);
(void)(t10);
W t11=w_fn_v_int(UINT64_C(2));
W t12=w_fn_vm_field(v0,wc[81],t11);
(void)(t12);
W t13=w_fn_v_int(UINT64_C(2));
W t14=w_fn_vm_field(v0,wc[82],t13);
(void)(t14);
W t15=w_fn_v_int(UINT64_C(3));
W t16=w_fn_vm_field(v0,wc[83],t15);
(void)(t16);
W t17=w_fn_v_int(UINT64_C(3));
W t18=w_fn_vm_field(v0,wc[84],t17);
(void)(t18);
W t19=w_fn_v_int(UINT64_C(1));
W t20=w_fn_vm_field(v0,wc[85],t19);
(void)(t20);
W t21=w_fn_v_int(UINT64_C(2));
W t22=w_fn_vm_field(v0,wc[86],t21);
(void)(t22);
W t23=w_fn_v_int(UINT64_C(1));
W t24=w_fn_vm_field(v0,wc[87],t23);
(void)(t24);
W t25=w_fn_v_int(UINT64_C(3));
W t26=w_fn_vm_field(v0,wc[88],t25);
(void)(t26);
W t27=w_fn_v_int(UINT64_C(3));
W t28=w_fn_vm_field(v0,wc[89],t27);
(void)(t28);
W t29=w_fn_v_int(UINT64_C(2));
W t30=w_fn_vm_field(v0,wc[90],t29);
(void)(t30);
W t31=w_fn_v_int(UINT64_C(3));
W t32=w_fn_vm_field(v0,wc[91],t31);
(void)(t32);
W t33=w_fn_v_int(UINT64_C(2));
W t34=w_fn_vm_field(v0,wc[92],t33);
(void)(t34);
W t35=w_fn_v_int(UINT64_C(2));
W t36=w_fn_vm_field(v0,wc[93],t35);
(void)(t36);
W t37=w_fn_v_int(UINT64_C(1));
W t38=w_fn_vm_field(v0,wc[94],t37);
(void)(t38);
W t39=w_fn_v_int(UINT64_C(1));
W t40=w_fn_vm_field(v0,wc[95],t39);
(void)(t40);
W t41=w_fn_v_int(UINT64_C(1));
W t42=w_fn_vm_field(v0,wc[96],t41);
(void)(t42);
W t43=w_fn_v_int(UINT64_C(1));
W t44=w_fn_vm_field(v0,wc[97],t43);
(void)(t44);
W t45=w_fn_v_int(UINT64_C(2));
W t46=w_fn_vm_field(v0,wc[98],t45);
(void)(t46);
W t47=w_fn_v_int(UINT64_C(3));
W t48=w_fn_vm_field(v0,wc[99],t47);
(void)(t48);
W t49=w_fn_v_int(UINT64_C(1));
W t50=w_fn_vm_field(v0,wc[73],t49);
(void)(t50);
W t51=w_fn_v_int(UINT64_C(1));
W t52=w_fn_vm_field(v0,wc[100],t51);
(void)(t52);
W t53=w_fn_v_int(UINT64_C(5));
W t54=w_fn_vm_field(v0,wc[101],t53);
(void)(t54);
W t55=w_fn_v_int(UINT64_C(3));
W t56=w_fn_vm_field(v0,wc[102],t55);
(void)(t56);
W t57=w_fn_v_int(UINT64_C(1));
W t58=w_fn_vm_field(v0,wc[103],t57);
(void)(t58);
W t59=w_fn_v_int(UINT64_C(1));
W t60=w_fn_vm_field(v0,wc[104],t59);
(void)(t60);
W t61=w_fn_v_int(UINT64_C(2));
W t62=w_fn_vm_field(v0,wc[105],t61);
(void)(t62);
W t63=w_fn_v_int(UINT64_C(1));
W t64=w_fn_vm_field(v0,wc[106],t63);
(void)(t64);
W t65=w_fn_v_int(UINT64_C(1));
W t66=w_fn_vm_field(v0,wc[107],t65);
(void)(t66);
W t67=w_fn_v_int(UINT64_C(1));
W t68=w_fn_vm_field(v0,wc[108],t67);
(void)(t68);
W t69=w_fn_v_int(UINT64_C(2));
W t70=w_fn_vm_field(v0,wc[109],t69);
(void)(t70);
W t71=w_fn_v_int(UINT64_C(1));
W t72=w_fn_vm_field(v0,wc[110],t71);
(void)(t72);
W t73=w_fn_v_int(UINT64_C(1));
W t74=w_fn_vm_field(v0,wc[111],t73);
(void)(t74);
W t75=w_fn_v_int(UINT64_C(1));
W t76=w_fn_vm_field(v0,wc[112],t75);
(void)(t76);
W t77=w_fn_v_int(UINT64_C(1));
W t78=w_fn_vm_field(v0,wc[113],t77);
(void)(t78);
W t79=w_fn_v_int(UINT64_C(0));
W t80=w_fn_vm_field(v0,wc[114],t79);
(void)(t80);
W t81=w_fn_v_int(UINT64_C(0));
W t82=w_fn_vm_field(v0,wc[115],t81);
(void)(t82);
W t83=w_fn_v_int(UINT64_C(2));
W t84=w_fn_vm_field(v0,wc[116],t83);
(void)(t84);
W t85=w_fn_v_int(UINT64_C(1));
W t86=w_fn_vm_field(v0,wc[117],t85);
(void)(t86);
W t87=w_fn_v_int(UINT64_C(4));
W t88=w_fn_vm_field(v0,wc[118],t87);
(void)(t88);
W t89=w_fn_v_int(UINT64_C(4));
W t90=w_fn_vm_field(v0,wc[119],t89);
(void)(t90);
W t91=w_fn_v_int(UINT64_C(2));
W t92=w_fn_vm_field(v0,wc[120],t91);
(void)(t92);
W t93=w_fn_v_int(UINT64_C(3));
W t94=w_fn_vm_field(v0,wc[121],t93);
(void)(t94);
W t95=w_fn_v_int(UINT64_C(2));
W t96=w_fn_vm_field(v0,wc[122],t95);
(void)(t96);
return (v0);
return 0;
}
static W w_fn_vh_bind(W v0,W v1){
W t0=w_fn_vm_index(v0,v1);
W v2=t0;
if(((W)(wi(v2)>=wi(UINT64_C(0))))){
W t1=w_fn_v_item(v0,((W)(((W)(v2*UINT64_C(2)))+UINT64_C(1))));
W t2=w_fn_v_number(t1);
W v3=t2;
W t3=!!(((W)(wi(v2)<wi(UINT64_C(8191))))); if(t3){
t3=!!(((W)(wi(v3)>=wi(UINT64_C(0)))));
}
W t4=!!(t3); if(t4){
t4=!!(((W)(wi(v3)<=wi(UINT64_C(5)))));
}
W t5=w_fn_v_must(t4,wc[123]);
(void)(t5);
W v4=ws(v1,UINT64_C(2),1);
W t6=sys_get(v4,UINT64_C(3));
W v5=t6;
W t7=sys_put(v4,UINT64_C(3),((W)(((W)(((W)(v5&(UINT64_C(0)-UINT64_C(65536))))|ws(((W)(v2+UINT64_C(1))),UINT64_C(3),0)))|v3)));
(void)(t7);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vh_call(W v0,W v1,W v2,W v3,W v4,W v5){
if(((W)(v0==UINT64_C(1)))){
W t0=w_fn_vn_kind(v1);
return (t0);
}
if(((W)(v0==UINT64_C(2)))){
W t1=w_fn_v_size(v1);
W t2=w_fn_v_int(t1);
return (t2);
}
if(((W)(v0==UINT64_C(3)))){
W t3=w_fn_vn_scalar(v1);
return (t3);
}
if(((W)(v0==UINT64_C(4)))){
W t4=w_fn_vn_parse(v1,UINT64_C(10));
W t5=w_fn_v_int(t4);
return (t5);
}
if(((W)(v0==UINT64_C(5)))){
W t6=w_fn_vn_decimal(v1);
return (t6);
}
if(((W)(v0==UINT64_C(6)))){
W t7=w_fn_v_number(v2);
W t8=w_fn_vn_parse(v1,t7);
W t9=w_fn_v_int(t8);
return (t9);
}
if(((W)(v0==UINT64_C(7)))){
W t10=w_fn_vs_has(v1,v2);
W t11=w_fn_v_bool(t10);
return (t11);
}
if(((W)(v0==UINT64_C(8)))){
W t12=w_fn_v_at(v1,v2,UINT64_C(1),v3);
return (t12);
}
if(((W)(v0==UINT64_C(9)))){
W t13=w_fn_v_set(v1,v2,v3);
return (t13);
}
if(((W)(v0==UINT64_C(10)))){
W t14=w_fn_vm_keys(v1);
return (t14);
}
if(((W)(v0==UINT64_C(11)))){
W t15=w_fn_v_add(v1,v2);
return (t15);
}
if(((W)(v0==UINT64_C(12)))){
W t16=w_fn_v_pop(v1);
return (t16);
}
if(((W)(v0==UINT64_C(13)))){
W t17=w_fn_v_number(v2);
W t18=w_fn_v_number(v3);
W t19=w_fn_vs_slice(v1,t17,t18,UINT64_C(0));
return (t19);
}
if(((W)(v0==UINT64_C(14)))){
W t20=w_fn_v_number(v3);
W t21=w_fn_vs_find(v1,v2,t20);
W t22=w_fn_v_int(t21);
return (t22);
}
if(((W)(v0==UINT64_C(15)))){
W t23=w_fn_vs_split(v1,v2,UINT64_C(0),UINT64_C(0));
return (t23);
}
if(((W)(v0==UINT64_C(16)))){
W t24=w_fn_vs_split(v1,v2,UINT64_C(1),v3);
return (t24);
}
if(((W)(v0==UINT64_C(17)))){
W t25=w_fn_vs_join(v1,v2);
return (t25);
}
if(((W)(v0==UINT64_C(18)))){
W t26=w_fn_v_raw(v1);
W t27=w_fn_v_number(v2);
W t28=w_fn_v_size(v1);
W t29=w_fn_v_offset(t27,t28,UINT64_C(0));
W t30=sys_byte(t26,((W)(UINT64_C(32)+t29)));
W t31=w_fn_v_int(t30);
return (t31);
}
if(((W)(v0==UINT64_C(19)))){
W t32=w_fn_v_number(v1);
W t33=w_fn_vs_point(t32);
return (t33);
}
if(((W)(v0==UINT64_C(20)))){
W t34=w_fn_vs_valid(v1);
(void)(t34);
W t35=w_fn_v_share(v1);
return (t35);
}
if(((W)(v0==UINT64_C(21)))){
W t36=w_fn_vs_count(v1);
W t37=w_fn_v_bool(((W)(wi(t36)>=wi(UINT64_C(0)))));
return (t37);
}
if(((W)(v0==UINT64_C(22)))){
W t38=w_fn_v_number(v1);
W t39=w_fn_v_block(UINT64_C(4),t38);
return (t39);
}
if(((W)(v0==UINT64_C(23)))){
W t40=w_fn_v_number(v1);
W t41=w_fn_v_number(v2);
W t42=w_fn_vs_pack(t40,t41);
return (t42);
}
if(((W)(v0==UINT64_C(24)))){
W t43=w_fn_v_number(v2);
W t44=w_fn_v_number(v3);
W t45=w_fn_vs_unpack(v1,t43,t44);
W t46=w_fn_v_int(t45);
return (t46);
}
if(((W)(v0==UINT64_C(25)))){
W t47=w_fn_v_number(v1);
W t48=w_fn_v_block(UINT64_C(7),t47);
return (t48);
}
if(((W)(v0==UINT64_C(26)))){
W t49=w_fn_v_raw(v1);
W t50=w_fn_v_size(v1);
W t51=w_fn_v_copy(UINT64_C(4),t49,UINT64_C(32),t50);
return (t51);
}
if(((W)(v0==UINT64_C(27)))){
W t52=w_fn_v_number(v2);
W t53=w_fn_v_number(v4);
W t54=w_fn_v_number(v5);
W t55=w_fn_vs_move(v1,t52,v3,t53,t54);
return (t55);
}
if(((W)(v0==UINT64_C(28)))){
W t56=w_fn_v_check(v1,UINT64_C(7));
(void)(t56);
W t57=w_fn_v_number(v2);
W t58=w_fn_v_number(v3);
W t59=w_fn_vs_bound(v1,t57,t58);
(void)(t59);
W t60=w_fn_v_number(v2);
W t61=w_fn_v_number(v3);
W t62=sys_fill(ws(v1,UINT64_C(2),1),((W)(UINT64_C(32)+t60)),t61,UINT64_C(0));
return (t62);
}
if(((W)(v0==UINT64_C(29)))){
W t63=w_fn_vs_valid(v1);
W t64=w_fn_v_int(t63);
return (t64);
}
if(((W)(v0==UINT64_C(30)))){
W t65=w_fn_vt_reject(v1);
return (t65);
}
if(((W)(v0==UINT64_C(31)))){
W t66=w_fn_v_truth(v1);
if(((W)(!t66))){
W t67=w_fn_vt_reject(v2);
return (t67);
}
return (UINT64_C(0));
}
if(((W)(v0==UINT64_C(32)))){
W t68=w_fn_vs_log(v1,UINT64_C(0));
return (t68);
}
if(((W)(v0==UINT64_C(33)))){
W t69=w_fn_vs_log(v1,UINT64_C(1));
return (t69);
}
if(((W)(v0==UINT64_C(34)))){
W t70=w_fn_vf_read(v1);
return (t70);
}
if(((W)(v0==UINT64_C(35)))){
W t71=w_fn_vf_name(v1);
W t72=w_fn_v_size(v1);
W t73=w_fn_v_raw(v2);
W t74=w_fn_v_size(v2);
W t75=sys_create(t71,t72,t73,t74);
return (t75);
}
if(((W)(v0==UINT64_C(36)))){
W t76=w_fn_vf_name(v1);
W t77=w_fn_v_size(v1);
W t78=sys_file(t76,t77,UINT64_C(0));
W t79=w_fn_v_bool(((W)(t78!=UINT64_C(0))));
return (t79);
}
if(((W)(v0==UINT64_C(37)))){
W t80=w_fn_vf_name(v1);
W t81=w_fn_v_size(v1);
W t82=sys_file(t80,t81,UINT64_C(0));
W t83=w_fn_v_bool(((W)(t82==UINT64_C(2))));
return (t83);
}
if(((W)(v0==UINT64_C(38)))){
W t84=w_fn_vf_name(v1);
W t85=w_fn_v_size(v1);
W t86=sys_file(t84,t85,UINT64_C(2));
return (t86);
}
if(((W)(v0==UINT64_C(39)))){
W t87=w_fn_vf_entries(v1);
return (t87);
}
if(((W)(v0==UINT64_C(40)))){
W t88=w_fn_vh_primitives();
return (t88);
}
if(((W)(v0==UINT64_C(41)))){
W t89=w_fn_vf_memory();
return (t89);
}
if(((W)(v0==UINT64_C(42)))){
W t90=w_fn_vm_del(v1,v2);
W t91=w_fn_v_bool(t90);
return (t91);
}
if(((W)(v0==UINT64_C(43)))){
W t92=w_fn_vn_bits(v1);
W t93=w_fn_vs_pack(t92,UINT64_C(8));
return (t93);
}
if(((W)(v0==UINT64_C(44)))){
W t94=w_fn_v_number(v2);
W t95=w_fn_v_truth(v4);
W t96=w_fn_vs_span(v1,t94,v3,t95);
W t97=w_fn_v_int(t96);
return (t97);
}
if(((W)(v0==UINT64_C(45)))){
W t98=w_fn_v_number(v2);
W t99=w_fn_v_number(v3);
W t100=w_fn_v_number(v4);
W t101=w_fn_vs_tally(v1,t98,t99,t100);
W t102=w_fn_v_int(t101);
return (t102);
}
if(((W)(v0==UINT64_C(46)))){
W t103=w_fn_v_raw(v2);
W t104=w_fn_v_size(v2);
W t105=w_fn_v_append_bytes(v1,t103,UINT64_C(32),t104);
return (t105);
}
if(((W)(v0==UINT64_C(47)))){
W t106=w_fn_v_number(v2);
W t107=w_fn_v_number(v3);
W t108=w_fn_vs_slice(v1,t106,t107,UINT64_C(1));
return (t108);
}
if(((W)(v0==UINT64_C(48)))){
W t109=w_fn_vf_part(v1,v2);
return (t109);
}
W t110=w_fn_vd_literal(wc[124]);
return (t110);
return 0;
}
static W w_fn_vb_rotate(W v0,W v1){
return (((W)(ws(v0,v1,1)|((W)(ws(v0,((W)(UINT64_C(32)-v1)),0)&UINT64_C(4294967295))))));
return 0;
}
static W w_fn_vb_be32(W v0,W v1,W v2){
W t0=sys_store(v0,v1,((W)(ws(v2,UINT64_C(24),1)&UINT64_C(255))));
(void)(t0);
W t1=sys_store(v0,((W)(v1+UINT64_C(1))),((W)(ws(v2,UINT64_C(16),1)&UINT64_C(255))));
(void)(t1);
W t2=sys_store(v0,((W)(v1+UINT64_C(2))),((W)(ws(v2,UINT64_C(8),1)&UINT64_C(255))));
(void)(t2);
W t3=sys_store(v0,((W)(v1+UINT64_C(3))),((W)(v2&UINT64_C(255))));
(void)(t3);
return (UINT64_C(0));
return 0;
}
static W w_fn_vb_constants(W v0,W v1){
W t0=sys_put(v0,UINT64_C(0),UINT64_C(1779033703));
(void)(t0);
W t1=sys_put(v0,UINT64_C(1),UINT64_C(3144134277));
(void)(t1);
W t2=sys_put(v0,UINT64_C(2),UINT64_C(1013904242));
(void)(t2);
W t3=sys_put(v0,UINT64_C(3),UINT64_C(2773480762));
(void)(t3);
W t4=sys_put(v0,UINT64_C(4),UINT64_C(1359893119));
(void)(t4);
W t5=sys_put(v0,UINT64_C(5),UINT64_C(2600822924));
(void)(t5);
W t6=sys_put(v0,UINT64_C(6),UINT64_C(528734635));
(void)(t6);
W t7=sys_put(v0,UINT64_C(7),UINT64_C(1541459225));
(void)(t7);
W t8=sys_put(v1,UINT64_C(0),UINT64_C(1116352408));
(void)(t8);
W t9=sys_put(v1,UINT64_C(1),UINT64_C(1899447441));
(void)(t9);
W t10=sys_put(v1,UINT64_C(2),UINT64_C(3049323471));
(void)(t10);
W t11=sys_put(v1,UINT64_C(3),UINT64_C(3921009573));
(void)(t11);
W t12=sys_put(v1,UINT64_C(4),UINT64_C(961987163));
(void)(t12);
W t13=sys_put(v1,UINT64_C(5),UINT64_C(1508970993));
(void)(t13);
W t14=sys_put(v1,UINT64_C(6),UINT64_C(2453635748));
(void)(t14);
W t15=sys_put(v1,UINT64_C(7),UINT64_C(2870763221));
(void)(t15);
W t16=sys_put(v1,UINT64_C(8),UINT64_C(3624381080));
(void)(t16);
W t17=sys_put(v1,UINT64_C(9),UINT64_C(310598401));
(void)(t17);
W t18=sys_put(v1,UINT64_C(10),UINT64_C(607225278));
(void)(t18);
W t19=sys_put(v1,UINT64_C(11),UINT64_C(1426881987));
(void)(t19);
W t20=sys_put(v1,UINT64_C(12),UINT64_C(1925078388));
(void)(t20);
W t21=sys_put(v1,UINT64_C(13),UINT64_C(2162078206));
(void)(t21);
W t22=sys_put(v1,UINT64_C(14),UINT64_C(2614888103));
(void)(t22);
W t23=sys_put(v1,UINT64_C(15),UINT64_C(3248222580));
(void)(t23);
W t24=sys_put(v1,UINT64_C(16),UINT64_C(3835390401));
(void)(t24);
W t25=sys_put(v1,UINT64_C(17),UINT64_C(4022224774));
(void)(t25);
W t26=sys_put(v1,UINT64_C(18),UINT64_C(264347078));
(void)(t26);
W t27=sys_put(v1,UINT64_C(19),UINT64_C(604807628));
(void)(t27);
W t28=sys_put(v1,UINT64_C(20),UINT64_C(770255983));
(void)(t28);
W t29=sys_put(v1,UINT64_C(21),UINT64_C(1249150122));
(void)(t29);
W t30=sys_put(v1,UINT64_C(22),UINT64_C(1555081692));
(void)(t30);
W t31=sys_put(v1,UINT64_C(23),UINT64_C(1996064986));
(void)(t31);
W t32=sys_put(v1,UINT64_C(24),UINT64_C(2554220882));
(void)(t32);
W t33=sys_put(v1,UINT64_C(25),UINT64_C(2821834349));
(void)(t33);
W t34=sys_put(v1,UINT64_C(26),UINT64_C(2952996808));
(void)(t34);
W t35=sys_put(v1,UINT64_C(27),UINT64_C(3210313671));
(void)(t35);
W t36=sys_put(v1,UINT64_C(28),UINT64_C(3336571891));
(void)(t36);
W t37=sys_put(v1,UINT64_C(29),UINT64_C(3584528711));
(void)(t37);
W t38=sys_put(v1,UINT64_C(30),UINT64_C(113926993));
(void)(t38);
W t39=sys_put(v1,UINT64_C(31),UINT64_C(338241895));
(void)(t39);
W t40=sys_put(v1,UINT64_C(32),UINT64_C(666307205));
(void)(t40);
W t41=sys_put(v1,UINT64_C(33),UINT64_C(773529912));
(void)(t41);
W t42=sys_put(v1,UINT64_C(34),UINT64_C(1294757372));
(void)(t42);
W t43=sys_put(v1,UINT64_C(35),UINT64_C(1396182291));
(void)(t43);
W t44=sys_put(v1,UINT64_C(36),UINT64_C(1695183700));
(void)(t44);
W t45=sys_put(v1,UINT64_C(37),UINT64_C(1986661051));
(void)(t45);
W t46=sys_put(v1,UINT64_C(38),UINT64_C(2177026350));
(void)(t46);
W t47=sys_put(v1,UINT64_C(39),UINT64_C(2456956037));
(void)(t47);
W t48=sys_put(v1,UINT64_C(40),UINT64_C(2730485921));
(void)(t48);
W t49=sys_put(v1,UINT64_C(41),UINT64_C(2820302411));
(void)(t49);
W t50=sys_put(v1,UINT64_C(42),UINT64_C(3259730800));
(void)(t50);
W t51=sys_put(v1,UINT64_C(43),UINT64_C(3345764771));
(void)(t51);
W t52=sys_put(v1,UINT64_C(44),UINT64_C(3516065817));
(void)(t52);
W t53=sys_put(v1,UINT64_C(45),UINT64_C(3600352804));
(void)(t53);
W t54=sys_put(v1,UINT64_C(46),UINT64_C(4094571909));
(void)(t54);
W t55=sys_put(v1,UINT64_C(47),UINT64_C(275423344));
(void)(t55);
W t56=sys_put(v1,UINT64_C(48),UINT64_C(430227734));
(void)(t56);
W t57=sys_put(v1,UINT64_C(49),UINT64_C(506948616));
(void)(t57);
W t58=sys_put(v1,UINT64_C(50),UINT64_C(659060556));
(void)(t58);
W t59=sys_put(v1,UINT64_C(51),UINT64_C(883997877));
(void)(t59);
W t60=sys_put(v1,UINT64_C(52),UINT64_C(958139571));
(void)(t60);
W t61=sys_put(v1,UINT64_C(53),UINT64_C(1322822218));
(void)(t61);
W t62=sys_put(v1,UINT64_C(54),UINT64_C(1537002063));
(void)(t62);
W t63=sys_put(v1,UINT64_C(55),UINT64_C(1747873779));
(void)(t63);
W t64=sys_put(v1,UINT64_C(56),UINT64_C(1955562222));
(void)(t64);
W t65=sys_put(v1,UINT64_C(57),UINT64_C(2024104815));
(void)(t65);
W t66=sys_put(v1,UINT64_C(58),UINT64_C(2227730452));
(void)(t66);
W t67=sys_put(v1,UINT64_C(59),UINT64_C(2361852424));
(void)(t67);
W t68=sys_put(v1,UINT64_C(60),UINT64_C(2428436474));
(void)(t68);
W t69=sys_put(v1,UINT64_C(61),UINT64_C(2756734187));
(void)(t69);
W t70=sys_put(v1,UINT64_C(62),UINT64_C(3204031479));
(void)(t70);
W t71=sys_put(v1,UINT64_C(63),UINT64_C(3329325298));
(void)(t71);
return (UINT64_C(0));
return 0;
}
static W w_fn_vb_sum(W v0,W v1,W v2){
W t0=sys_get(v0,v1);
W t1=sys_put(v0,v1,((W)(((W)(t0+v2))&UINT64_C(4294967295))));
return (t1);
return 0;
}
static W w_fn_vb_block(W v0,W v1,W v2,W v3,W v4){
W v5=UINT64_C(0);
for(;;){
if(!(((W)(wi(v5)<wi(UINT64_C(16))))))break;
W v6=((W)(v1+((W)(v5*UINT64_C(4)))));
W t0=sys_byte(v0,v6);
W t1=sys_byte(v0,((W)(v6+UINT64_C(1))));
W t2=sys_byte(v0,((W)(v6+UINT64_C(2))));
W t3=sys_byte(v0,((W)(v6+UINT64_C(3))));
W t4=sys_put(v4,v5,((W)(((W)(((W)(ws(t0,UINT64_C(24),0)|ws(t1,UINT64_C(16),0)))|ws(t2,UINT64_C(8),0)))|t3)));
(void)(t4);
v5=((W)(v5+UINT64_C(1)));
}
for(;;){
if(!(((W)(wi(v5)<wi(UINT64_C(64))))))break;
W t5=sys_get(v4,((W)(v5-UINT64_C(15))));
W v7=t5;
W t6=sys_get(v4,((W)(v5-UINT64_C(2))));
W v8=t6;
W t7=w_fn_vb_rotate(v7,UINT64_C(7));
W t8=w_fn_vb_rotate(v7,UINT64_C(18));
W v9=((W)(((W)(t7^t8))^ws(v7,UINT64_C(3),1)));
W t9=w_fn_vb_rotate(v8,UINT64_C(17));
W t10=w_fn_vb_rotate(v8,UINT64_C(19));
W v10=((W)(((W)(t9^t10))^ws(v8,UINT64_C(10),1)));
W t11=sys_get(v4,((W)(v5-UINT64_C(16))));
W t12=sys_get(v4,((W)(v5-UINT64_C(7))));
W t13=sys_put(v4,v5,((W)(((W)(((W)(((W)(t11+v9))+t12))+v10))&UINT64_C(4294967295))));
(void)(t13);
v5=((W)(v5+UINT64_C(1)));
}
W t14=sys_get(v2,UINT64_C(0));
W v11=t14;
W t15=sys_get(v2,UINT64_C(1));
W v12=t15;
W t16=sys_get(v2,UINT64_C(2));
W v13=t16;
W t17=sys_get(v2,UINT64_C(3));
W v14=t17;
W t18=sys_get(v2,UINT64_C(4));
W v15=t18;
W t19=sys_get(v2,UINT64_C(5));
W v16=t19;
W t20=sys_get(v2,UINT64_C(6));
W v17=t20;
W t21=sys_get(v2,UINT64_C(7));
W v18=t21;
v5=UINT64_C(0);
for(;;){
if(!(((W)(wi(v5)<wi(UINT64_C(64))))))break;
W t22=w_fn_vb_rotate(v15,UINT64_C(6));
W t23=w_fn_vb_rotate(v15,UINT64_C(11));
W t24=w_fn_vb_rotate(v15,UINT64_C(25));
W v19=((W)(((W)(t22^t23))^t24));
W t25=sys_get(v3,v5);
W t26=sys_get(v4,v5);
W v20=((W)(((W)(((W)(((W)(v18+v19))+((W)(((W)(v15&v16))^((W)(((W)(~v15))&v17))))))+t25))+t26));
W t27=w_fn_vb_rotate(v11,UINT64_C(2));
W t28=w_fn_vb_rotate(v11,UINT64_C(13));
W t29=w_fn_vb_rotate(v11,UINT64_C(22));
W v21=((W)(((W)(t27^t28))^t29));
W v22=((W)(((W)(((W)(v11&v12))^((W)(v11&v13))))^((W)(v12&v13))));
v18=v17;
v17=v16;
v16=v15;
v15=((W)(((W)(v14+v20))&UINT64_C(4294967295)));
v14=v13;
v13=v12;
v12=v11;
v11=((W)(((W)(((W)(v20+v21))+v22))&UINT64_C(4294967295)));
v5=((W)(v5+UINT64_C(1)));
}
W t30=w_fn_vb_sum(v2,UINT64_C(0),v11);
(void)(t30);
W t31=w_fn_vb_sum(v2,UINT64_C(1),v12);
(void)(t31);
W t32=w_fn_vb_sum(v2,UINT64_C(2),v13);
(void)(t32);
W t33=w_fn_vb_sum(v2,UINT64_C(3),v14);
(void)(t33);
W t34=w_fn_vb_sum(v2,UINT64_C(4),v15);
(void)(t34);
W t35=w_fn_vb_sum(v2,UINT64_C(5),v16);
(void)(t35);
W t36=w_fn_vb_sum(v2,UINT64_C(6),v17);
(void)(t36);
W t37=w_fn_vb_sum(v2,UINT64_C(7),v18);
(void)(t37);
return (UINT64_C(0));
return 0;
}
static W w_fn_vb_sha256(void){
W t0=w_fn_vt_stack();
W t1=w_fn_vt_slot(UINT64_C(0));
W t2=sys_get(t0,t1);
W v0=t2;
W t3=w_fn_v_tag(v0);
if(((W)(t3!=UINT64_C(4)))){
return (UINT64_C(0));
}
W t4=w_fn_v_size(v0);
W v1=t4;
W v2=((W)(((W)(v1+UINT64_C(9)))+wd(((W)(UINT64_C(119)-wd(v1,UINT64_C(64),1))),UINT64_C(64),1)));
if(((W)(wi(v2)>wi(UINT64_C(33554432))))){
return (UINT64_C(0));
}
W t5=sys_new(UINT64_C(64));
W v3=t5;
W t6=sys_new(UINT64_C(512));
W v4=t6;
W t7=sys_new(UINT64_C(512));
W v5=t7;
W t8=w_fn_vb_constants(v3,v4);
(void)(t8);
W v6=UINT64_C(0);
for(;;){
if(!(((W)(wi(((W)(v6+UINT64_C(64))))<=wi(v1)))))break;
W t9=w_fn_vt_tick();
(void)(t9);
W t10=w_fn_vb_block(ws(v0,UINT64_C(2),1),((W)(UINT64_C(32)+v6)),v3,v4,v5);
(void)(t10);
v6=((W)(v6+UINT64_C(64)));
}
W t11=sys_new(((W)(v2-v6)));
W v7=t11;
W t12=sys_fill(v7,UINT64_C(0),((W)(v2-v6)),UINT64_C(0));
(void)(t12);
if(((W)(wi(v1)>wi(v6)))){
W t13=sys_move(v7,UINT64_C(0),ws(v0,UINT64_C(2),1),((W)(UINT64_C(32)+v6)),((W)(v1-v6)));
(void)(t13);
}
W t14=sys_store(v7,((W)(v1-v6)),UINT64_C(128));
(void)(t14);
W t15=w_fn_vb_be32(v7,((W)(((W)(v2-v6))-UINT64_C(4))),((W)(v1*UINT64_C(8))));
(void)(t15);
W t16=w_fn_vt_tick();
(void)(t16);
W t17=w_fn_vb_block(v7,UINT64_C(0),v3,v4,v5);
(void)(t17);
if(((W)(((W)(v2-v6))==UINT64_C(128)))){
W t18=w_fn_vt_tick();
(void)(t18);
W t19=w_fn_vb_block(v7,UINT64_C(64),v3,v4,v5);
(void)(t19);
}
W t20=w_fn_v_block(UINT64_C(4),UINT64_C(32));
W v8=t20;
W v9=UINT64_C(0);
for(;;){
if(!(((W)(wi(v9)<wi(UINT64_C(8))))))break;
W t21=sys_get(v3,v9);
W t22=w_fn_vb_be32(ws(v8,UINT64_C(2),1),((W)(UINT64_C(32)+((W)(v9*UINT64_C(4))))),t21);
(void)(t22);
v9=((W)(v9+UINT64_C(1)));
}
W t23=sys_free(v5);
(void)(t23);
W t24=sys_free(v3);
(void)(t24);
W t25=sys_free(v4);
(void)(t25);
W t26=sys_free(v7);
(void)(t26);
W t27=w_fn_vt_push(v8);
(void)(t27);
return (UINT64_C(1));
return 0;
}
static W w_fn_vb_table(W v0,W v1){
W t0=w_fn_v_tag(v0);
W t1=!!(((W)(t0!=UINT64_C(5)))); if(!t1){
W t2=w_fn_v_size(v0);
t1=!!(((W)(t2!=UINT64_C(8))));
}
if(t1){
return (UINT64_C(0));
}
W v2=UINT64_C(0);
for(;;){
if(!(((W)(wi(v2)<wi(UINT64_C(8))))))break;
W t3=w_fn_v_item(v0,v2);
W v3=t3;
W t4=w_fn_v_tag(v3);
W t5=!!(((W)(t4!=UINT64_C(5)))); if(!t5){
W t6=w_fn_v_size(v3);
t5=!!(((W)(t6!=UINT64_C(256))));
}
if(t5){
return (UINT64_C(0));
}
W v4=UINT64_C(0);
for(;;){
if(!(((W)(wi(v4)<wi(UINT64_C(256))))))break;
W t7=w_fn_v_item(v3,v4);
W v5=t7;
W t8=w_fn_v_tag(v5);
if(((W)(t8!=UINT64_C(2)))){
return (UINT64_C(0));
}
W t9=w_fn_v_number(v5);
W v6=t9;
W t10=!!(((W)(wi(v6)<wi(UINT64_C(0))))); if(!t10){
t10=!!(((W)(wi(v6)>wi(UINT64_C(4294967295)))));
}
if(t10){
return (UINT64_C(0));
}
W t11=sys_put(v1,((W)(((W)(UINT64_C(256)*v2))+v4)),v6);
(void)(t11);
v4=((W)(v4+UINT64_C(1)));
}
v2=((W)(v2+UINT64_C(1)));
}
return (UINT64_C(1));
return 0;
}
static W w_fn_vb_zip_crc(void){
W t0=w_fn_vt_stack();
W t1=w_fn_vt_slot(UINT64_C(0));
W t2=sys_get(t0,t1);
W v0=t2;
W t3=w_fn_v_tag(v0);
W t4=!!(((W)(t3!=UINT64_C(4)))); if(!t4){
W t5=w_fn_v_size(v0);
t4=!!(((W)(wi(t5)<wi(UINT64_C(1024)))));
}
if(t4){
return (UINT64_C(0));
}
W t6=sys_new(UINT64_C(16384));
W v1=t6;
W t7=w_fn_vt_stack();
W t8=w_fn_vt_slot(UINT64_C(1));
W t9=sys_get(t7,t8);
W t10=w_fn_vb_table(t9,v1);
if(((W)(!t10))){
W t11=sys_free(v1);
(void)(t11);
return (UINT64_C(0));
}
W t12=w_fn_v_size(v0);
W v2=t12;
W v3=UINT64_C(0);
W v4=UINT64_C(4294967295);
for(;;){
if(!(((W)(wi(((W)(v3+UINT64_C(8))))<=wi(v2)))))break;
W t13=w_fn_vt_tick();
(void)(t13);
W t14=sys_get(ws(v0,UINT64_C(2),1),((W)(UINT64_C(4)+ws(v3,UINT64_C(3),1))));
W v5=t14;
W v6=ws(v5,UINT64_C(32),1);
v5=((W)(((W)(v5&UINT64_C(4294967295)))^v4));
W t15=sys_get(v1,((W)(UINT64_C(1792)+((W)(v5&UINT64_C(255))))));
W t16=sys_get(v1,((W)(UINT64_C(1536)+((W)(ws(v5,UINT64_C(8),1)&UINT64_C(255))))));
W t17=sys_get(v1,((W)(UINT64_C(1280)+((W)(ws(v5,UINT64_C(16),1)&UINT64_C(255))))));
W t18=sys_get(v1,((W)(UINT64_C(1024)+ws(v5,UINT64_C(24),1))));
W t19=sys_get(v1,((W)(UINT64_C(768)+((W)(v6&UINT64_C(255))))));
W t20=sys_get(v1,((W)(UINT64_C(512)+((W)(ws(v6,UINT64_C(8),1)&UINT64_C(255))))));
W t21=sys_get(v1,((W)(UINT64_C(256)+((W)(ws(v6,UINT64_C(16),1)&UINT64_C(255))))));
W t22=sys_get(v1,ws(v6,UINT64_C(24),1));
v4=((W)(((W)(((W)(((W)(((W)(((W)(((W)(t15^t16))^t17))^t18))^t19))^t20))^t21))^t22));
v3=((W)(v3+UINT64_C(8)));
}
if(((W)(wi(((W)(v3+UINT64_C(4))))<=wi(v2)))){
W t23=w_fn_vs_unpack(v0,v3,UINT64_C(4));
W v7=((W)(t23^v4));
W t24=sys_get(v1,((W)(UINT64_C(768)+((W)(v7&UINT64_C(255))))));
W t25=sys_get(v1,((W)(UINT64_C(512)+((W)(ws(v7,UINT64_C(8),1)&UINT64_C(255))))));
W t26=sys_get(v1,((W)(UINT64_C(256)+((W)(ws(v7,UINT64_C(16),1)&UINT64_C(255))))));
W t27=sys_get(v1,ws(v7,UINT64_C(24),1));
v4=((W)(((W)(((W)(t24^t25))^t26))^t27));
v3=((W)(v3+UINT64_C(4)));
}
for(;;){
if(!(((W)(wi(v3)<wi(v2)))))break;
W t28=w_fn_v_byte(v0,v3);
W t29=sys_get(v1,((W)(((W)(v4^t28))&UINT64_C(255))));
v4=((W)(t29^ws(v4,UINT64_C(8),1)));
v3=((W)(v3+UINT64_C(1)));
}
W t30=sys_free(v1);
(void)(t30);
W t31=w_fn_v_int(((W)(v4^UINT64_C(4294967295))));
W t32=w_fn_vt_push(t31);
(void)(t32);
return (UINT64_C(1));
return 0;
}
static W w_fn_v_tag(W v0){
if(((W)(v0==UINT64_C(0)))){
return (UINT64_C(0));
}
W t0=!!(((W)(wi(v0)<=wi(UINT64_C(2))))); if(t0){
t0=!!(((W)(wi(v0)>wi(UINT64_C(0)))));
}
if(t0){
return (UINT64_C(1));
}
if(((W)(((W)(v0&UINT64_C(3)))==UINT64_C(3)))){
return (UINT64_C(2));
}
W t1=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(0));
return (t1);
return 0;
}
static W w_fn_v_heap(W v0){
W t0=!!(((W)(v0!=UINT64_C(0)))); if(t0){
t0=!!(((W)(((W)(v0&UINT64_C(3)))==UINT64_C(0))));
}
return (t0);
return 0;
}
static W w_fn_v_must(W v0,W v1){
if(((W)(!v0))){
W t0=w_fn_vd_literal(v1);
(void)(t0);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_v_new(W v0,W v1,W v2,W v3){
W t0=sys_new(((W)(UINT64_C(32)+v3)));
W v4=t0;
W t1=sys_put(v4,UINT64_C(0),v0);
(void)(t1);
W t2=sys_put(v4,UINT64_C(1),UINT64_C(1));
(void)(t2);
if(v1){
W t3=sys_put(v4,UINT64_C(2),v1);
(void)(t3);
}
if(v2){
W t4=sys_put(v4,UINT64_C(3),v2);
(void)(t4);
}
return (ws(v4,UINT64_C(2),0));
return 0;
}
static W w_fn_v_check(W v0,W v1){
W t0=w_fn_v_tag(v0);
if(((W)(t0!=v1))){
W t1=w_fn_vd_literal(wc[125]);
(void)(t1);
}
return (v0);
return 0;
}
static W w_fn_v_share(W v0){
W t0=w_fn_v_heap(v0);
if(t0){
W v1=ws(v0,UINT64_C(2),1);
W t1=sys_get(v1,UINT64_C(1));
W t2=sys_put(v1,UINT64_C(1),((W)(t1+UINT64_C(1))));
(void)(t2);
}
return (v0);
return 0;
}
static W w_fn_v_defer(W v0,W v1){
W t0=w_fn_v_heap(v0);
if(t0){
W v2=ws(v0,UINT64_C(2),1);
W t1=sys_get(v2,UINT64_C(1));
W v3=t1;
if(((W)(v3==UINT64_C(1)))){
W t2=sys_put(v2,UINT64_C(1),v1);
(void)(t2);
return (v2);
}
W t3=sys_put(v2,UINT64_C(1),((W)(v3-UINT64_C(1))));
(void)(t3);
}
return (v1);
return 0;
}
static W w_fn_v_drop(W v0){
W t0=w_fn_v_heap(v0);
if(((W)(!t0))){
return (UINT64_C(0));
}
W v1=ws(v0,UINT64_C(2),1);
W t1=sys_get(v1,UINT64_C(1));
W v2=t1;
W t2=sys_put(v1,UINT64_C(1),((W)(v2-UINT64_C(1))));
(void)(t2);
if(((W)(v2!=UINT64_C(1)))){
return (UINT64_C(0));
}
for(;;){
if(!(v1))break;
W v3=v1;
W t3=sys_get(v3,UINT64_C(1));
v1=t3;
W t4=sys_get(v3,UINT64_C(0));
W v4=t4;
W t5=!!(((W)(v4==UINT64_C(5)))); if(!t5){
t5=!!(((W)(v4==UINT64_C(6))));
}
if(t5){
W t6=sys_get(v3,UINT64_C(2));
W v5=t6;
if(((W)(v4==UINT64_C(6)))){
W t7=sys_get(v3,UINT64_C(3));
W v6=t7;
if(v6){
W t8=sys_free(v6);
(void)(t8);
}
v5=((W)(v5*UINT64_C(2)));
}
W v7=UINT64_C(0);
for(;;){
if(!(((W)(wi(v7)<wi(v5)))))break;
W t9=sys_get(v3,((W)(UINT64_C(4)+v7)));
W t10=w_fn_v_defer(t9,v1);
v1=t10;
v7=((W)(v7+UINT64_C(1)));
}
}
W t11=sys_free(v3);
(void)(t11);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_v_int(W v0){
W t0=!!(((W)(wi(v0)>=wi((UINT64_C(0)-UINT64_C(2305843009213693952)))))); if(t0){
t0=!!(((W)(wi(v0)<wi(UINT64_C(2305843009213693952)))));
}
if(t0){
return (((W)(ws(v0,UINT64_C(2),0)|UINT64_C(3))));
}
W t1=w_fn_v_new(UINT64_C(2),UINT64_C(0),v0,UINT64_C(0));
return (t1);
return 0;
}
static W w_fn_v_number(W v0){
if(((W)(((W)(v0&UINT64_C(3)))==UINT64_C(3)))){
if(((W)(wi(v0)<wi(UINT64_C(0))))){
return (((W)(ws(v0,UINT64_C(2),1)|(UINT64_C(0)-UINT64_C(4611686018427387904)))));
}
return (ws(v0,UINT64_C(2),1));
}
W t0=w_fn_v_heap(v0);
W t1=!!(((W)(!t0))); if(!t1){
W t2=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(0));
t1=!!(((W)(t2!=UINT64_C(2))));
}
if(t1){
W t3=w_fn_vd_kind(wc[126],v0);
(void)(t3);
}
W t4=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(3));
return (t4);
return 0;
}
static W w_fn_v_bool(W v0){
if(v0){
return (UINT64_C(2));
}
return (UINT64_C(1));
return 0;
}
static W w_fn_v_truth(W v0){
W t0=!!(((W)(v0==UINT64_C(0)))); if(!t0){
t0=!!(((W)(v0==UINT64_C(1))));
}
if(t0){
return (UINT64_C(0));
}
if(((W)(v0==UINT64_C(2)))){
return (UINT64_C(1));
}
if(((W)(((W)(v0&UINT64_C(3)))==UINT64_C(3)))){
return (((W)(v0!=UINT64_C(3))));
}
W v1=ws(v0,UINT64_C(2),1);
W t1=sys_get(v1,UINT64_C(0));
W v2=t1;
if(((W)(v2==UINT64_C(2)))){
W t2=sys_get(v1,UINT64_C(3));
return (((W)(t2!=UINT64_C(0))));
}
if(((W)(v2==UINT64_C(3)))){
W t3=sys_get(v1,UINT64_C(3));
return (((W)(ws(t3,UINT64_C(1),0)!=UINT64_C(0))));
}
W t4=sys_get(v1,UINT64_C(2));
return (((W)(t4!=UINT64_C(0))));
return 0;
}
static W w_fn_v_size(W v0){
W t0=w_fn_v_tag(v0);
if(((W)(wi(t0)<wi(UINT64_C(4))))){
W t1=w_fn_vd_literal(wc[127]);
(void)(t1);
}
W t2=sys_get(ws(v0,UINT64_C(2),1),UINT64_C(2));
return (t2);
return 0;
}
static W w_fn_v_offset(W v0,W v1,W v2){
if(((W)(wi(v0)<wi(UINT64_C(0))))){
v0=((W)(v0+v1));
}
W t0=!!(((W)(wi(v0)<wi(UINT64_C(0))))); if(!t0){
t0=!!(((W)(wi(v0)>wi(v1))));
}
W t1=!!(t0); if(!t1){
W t2=!!(((W)(!v2))); if(t2){
t2=!!(((W)(v0==v1)));
}
t1=!!(t2);
}
if(t1){
W t3=w_fn_vd_index(v0,v1);
(void)(t3);
}
return (v0);
return 0;
}
static W w_fn_v_limit(W v0){
W t0=!!(((W)(wi(v0)>=wi(UINT64_C(0))))); if(t0){
t0=!!(((W)(wi(v0)<=wi(UINT64_C(33554432)))));
}
W t1=w_fn_v_must(t0,wc[128]);
(void)(t1);
return (v0);
return 0;
}
static W w_fn_v_room(W v0,W v1){
W t0=sys_len(v0);
W v2=t0;
if(((W)(wi(((W)(v1+UINT64_C(32))))>wi(v2)))){
W v3=((W)(v2*UINT64_C(2)));
if(((W)(wi(v3)<wi(((W)(v1+UINT64_C(32))))))){
v3=((W)(v1+UINT64_C(32)));
}
W t1=sys_resize(v0,v3);
(void)(t1);
}
return (UINT64_C(0));
return 0;
}
static W w_fn_v_list(void){
W t0=w_fn_v_new(UINT64_C(5),UINT64_C(0),UINT64_C(0),UINT64_C(0));
return (t0);
return 0;
}
static W w_fn_v_reserve(W v0){
W t0=!!(((W)(wi(v0)>=wi(UINT64_C(0))))); if(t0){
t0=!!(((W)(wi(v0)<=wi(UINT64_C(1048576)))));
}
W t1=w_fn_v_must(t0,wc[129]);
(void)(t1);
W t2=w_fn_v_new(UINT64_C(5),UINT64_C(0),UINT64_C(0),((W)(v0*UINT64_C(8))));
return (t2);
return 0;
}
static W w_fn_v_take(W v0,W v1){
W t0=w_fn_v_check(v0,UINT64_C(5));
(void)(t0);
W v2=ws(v0,UINT64_C(2),1);
W t1=sys_get(v2,UINT64_C(2));
W v3=t1;
W t2=w_fn_v_must(((W)(wi(v3)<wi(UINT64_C(1048576)))),wc[129]);
(void)(t2);
W t3=w_fn_v_room(v2,((W)(((W)(v3+UINT64_C(1)))*UINT64_C(8))));
(void)(t3);
W t4=sys_put(v2,((W)(UINT64_C(4)+v3)),v1);
(void)(t4);
W t5=sys_put(v2,UINT64_C(2),((W)(v3+UINT64_C(1))));
(void)(t5);
return (UINT64_C(0));
return 0;
}
static W w_fn_v_add(W v0,W v1){
W t0=w_fn_v_share(v1);
W t1=w_fn_v_take(v0,t0);
return (t1);
return 0;
}
static W w_fn_v_item(W v0,W v1){
W t0=sys_get(ws(v0,UINT64_C(2),1),((W)(v1+UINT64_C(4))));
return (t0);
return 0;
}
static W w_fn_v_set_item(W v0,W v1,W v2){
W t0=w_fn_v_item(v0,v1);
W v3=t0;
W t1=w_fn_v_share(v2);
W t2=sys_put(ws(v0,UINT64_C(2),1),((W)(v1+UINT64_C(4))),t1);
(void)(t2);
W t3=w_fn_v_drop(v3);
(void)(t3);
return (UINT64_C(0));
return 0;
}
static W w_fn_v_pop(W v0){
W t0=w_fn_v_check(v0,UINT64_C(5));
(void)(t0);
W t1=w_fn_v_size(v0);
W v1=t1;
W t2=w_fn_v_must(((W)(wi(v1)>wi(UINT64_C(0)))),wc[130]);
(void)(t2);
W t3=sys_put(ws(v0,UINT64_C(2),1),UINT64_C(2),((W)(v1-UINT64_C(1))));
(void)(t3);
W t4=w_fn_v_item(v0,((W)(v1-UINT64_C(1))));
return (t4);
return 0;
}
static W w_fn_v_seq(W v0,W v1,W v2){
W t0=w_fn_v_reserve(((W)(v2-v1)));
W v3=t0;
W v4=v1;
for(;;){
if(!(((W)(wi(v4)<wi(v2)))))break;
W t1=w_fn_v_item(v0,v4);
W t2=w_fn_v_add(v3,t1);
(void)(t2);
v4=((W)(v4+UINT64_C(1)));
}
return (v3);
return 0;
}
static W w_fn_v_raw(W v0){
W t0=w_fn_v_tag(v0);
W v1=t0;
W t1=!!(((W)(v1==UINT64_C(4)))); if(!t1){
t1=!!(((W)(v1==UINT64_C(7))));
}
W t2=w_fn_v_must(t1,wc[131]);
(void)(t2);
return (ws(v0,UINT64_C(2),1));
return 0;
}
static W w_fn_v_string(W v0){
W t0=w_fn_v_check(v0,UINT64_C(4));
(void)(t0);
return (ws(v0,UINT64_C(2),1));
return 0;
}
static W w_fn_v_block(W v0,W v1){
W t0=w_fn_v_limit(v1);
W t1=w_fn_v_new(v0,t0,UINT64_C(0),v1);
return (t1);
return 0;
}
static W w_fn_v_copy(W v0,W v1,W v2,W v3){
W t0=w_fn_v_block(v0,v3);
W v4=t0;
if(((W)(wi(v3)>wi(UINT64_C(0))))){
W t1=sys_move(ws(v4,UINT64_C(2),1),UINT64_C(32),v1,v2,v3);
(void)(t1);
}
return (v4);
return 0;
}
static W w_fn_v_literal(W v0){
W t0=sys_len(v0);
W t1=w_fn_v_copy(UINT64_C(4),v0,UINT64_C(0),t0);
return (t1);
return 0;
}
static W w_fn_v_const_bytes(W v0,W v1){
W t0=w_fn_v_tag(v0);
W t1=!!(((W)(t0==UINT64_C(4)))); if(t1){
W t2=w_fn_v_size(v0);
W t3=sys_len(v1);
t1=!!(((W)(t2==t3)));
}
W t4=!!(t1); if(t4){
W t5=sys_len(v1);
W t6=sys_compare(ws(v0,UINT64_C(2),1),UINT64_C(32),v1,UINT64_C(0),t5);
t4=!!(((W)(t6==UINT64_C(0))));
}
return (t4);
return 0;
}
static W w_fn_v_byte(W v0,W v1){
W t0=sys_byte(ws(v0,UINT64_C(2),1),((W)(UINT64_C(32)+v1)));
return (t0);
return 0;
}
static W w_fn_v_store(W v0,W v1,W v2){
W t0=sys_store(ws(v0,UINT64_C(2),1),((W)(UINT64_C(32)+v1)),v2);
return (t0);
return 0;
}
static W w_fn_v_cat(W v0,W v1){
W t0=w_fn_v_size(v0);
W v2=t0;
W t1=w_fn_v_size(v1);
W v3=t1;
W t2=w_fn_v_tag(v0);
W v4=t2;
if(((W)(v4==UINT64_C(5)))){
W t3=w_fn_v_check(v1,UINT64_C(5));
(void)(t3);
W t4=w_fn_v_reserve(((W)(v2+v3)));
W v5=t4;
W v6=UINT64_C(0);
for(;;){
if(!(((W)(wi(v6)<wi(v2)))))break;
W t5=w_fn_v_item(v0,v6);
W t6=w_fn_v_add(v5,t5);
(void)(t6);
v6=((W)(v6+UINT64_C(1)));
}
v6=UINT64_C(0);
for(;;){
if(!(((W)(wi(v6)<wi(v3)))))break;
W t7=w_fn_v_item(v1,v6);
W t8=w_fn_v_add(v5,t7);
(void)(t8);
v6=((W)(v6+UINT64_C(1)));
}
return (v5);
}
W t9=w_fn_v_check(v0,UINT64_C(4));
(void)(t9);
W t10=w_fn_v_check(v1,UINT64_C(4));
(void)(t10);
W t11=w_fn_v_block(UINT64_C(4),((W)(v2+v3)));
W v7=t11;
W t12=sys_move(ws(v7,UINT64_C(2),1),UINT64_C(32),ws(v0,UINT64_C(2),1),UINT64_C(32),v2);
(void)(t12);
W t13=sys_move(ws(v7,UINT64_C(2),1),((W)(UINT64_C(32)+v2)),ws(v1,UINT64_C(2),1),UINT64_C(32),v3);
(void)(t13);
return (v7);
return 0;
}
static W w_fn_v_append_bytes(W v0,W v1,W v2,W v3){
W t0=w_fn_v_check(v0,UINT64_C(7));
(void)(t0);
W v4=ws(v0,UINT64_C(2),1);
W t1=sys_get(v4,UINT64_C(2));
W v5=t1;
W t2=w_fn_v_limit(((W)(v5+v3)));
W v6=t2;
W t3=w_fn_v_room(v4,v6);
(void)(t3);
W t4=sys_move(v4,((W)(UINT64_C(32)+v5)),v1,v2,v3);
(void)(t4);
W t5=sys_put(v4,UINT64_C(2),v6);
(void)(t5);
return (UINT64_C(0));
return 0;
}
static W w_fn_v_append_byte(W v0,W v1){
W t0=w_fn_v_check(v0,UINT64_C(7));
(void)(t0);
W v2=ws(v0,UINT64_C(2),1);
W t1=sys_get(v2,UINT64_C(2));
W v3=t1;
W t2=w_fn_v_limit(((W)(v3+UINT64_C(1))));
W t3=w_fn_v_room(v2,t2);
(void)(t3);
W t4=sys_store(v2,((W)(UINT64_C(32)+v3)),v1);
(void)(t4);
W t5=sys_put(v2,UINT64_C(2),((W)(v3+UINT64_C(1))));
(void)(t5);
return (UINT64_C(0));
return 0;
}
static W w_fn_v_text_order(W v0,W v1){
W t0=w_fn_v_size(v0);
W v2=t0;
W t1=w_fn_v_size(v1);
W v3=t1;
W t2=w_fn_v_string(v0);
W t3=w_fn_v_string(v1);
W t4; if(((W)(wi(v2)<wi(v3)))){
t4=v2;
}else{
t4=v3;
}
W t5=sys_compare(t2,UINT64_C(32),t3,UINT64_C(32),t4);
W v4=t5;
if(v4){
return (v4);
}
return (((W)(v2-v3)));
return 0;
}
static W w_fn_vs_count(W v0){
W t0=w_fn_v_string(v0);
W v1=t0;
W v2=UINT64_C(32);
W t1=sys_get(v1,UINT64_C(2));
W v3=((W)(UINT64_C(32)+t1));
W v4=UINT64_C(0);
for(;;){
if(!(((W)(wi(v2)<wi(v3)))))break;
if(((W)(((W)(v2&UINT64_C(7)))==UINT64_C(0)))){
for(;;){
W t2=!!(((W)(wi(((W)(v3-v2)))>=wi(UINT64_C(8))))); if(t2){
W t3=sys_get(v1,ws(v2,UINT64_C(3),1));
t2=!!(((W)(((W)(t3&(UINT64_C(0)-UINT64_C(9187201950435737472))))==UINT64_C(0))));
}
if(!(t2))break;
v2=((W)(v2+UINT64_C(8)));
v4=((W)(v4+UINT64_C(8)));
}
if(((W)(v2==v3))){
break;
}
}
W t4=sys_byte(v1,v2);
W v5=t4;
v2=((W)(v2+UINT64_C(1)));
v4=((W)(v4+UINT64_C(1)));
if(((W)(wi(v5)<wi(UINT64_C(128))))){
continue;
}
W t5=!!(((W)(wi(v5)<wi(UINT64_C(194))))); if(!t5){
t5=!!(((W)(wi(v5)>=wi(UINT64_C(245)))));
}
if(t5){
return ((UINT64_C(0)-UINT64_C(1)));
}
W t6; if(((W)(wi(v5)<wi(UINT64_C(224))))){
t6=UINT64_C(1);
}else{
W t7; if(((W)(wi(v5)<wi(UINT64_C(240))))){
t7=UINT64_C(2);
}else{
t7=UINT64_C(3);
}
t6=t7;
}
W v6=t6;
if(((W)(wi(((W)(v3-v2)))<wi(v6)))){
return ((UINT64_C(0)-UINT64_C(1)));
}
W t8=sys_byte(v1,v2);
W v7=t8;
W t9=!!(((W)(v5==UINT64_C(224)))); if(t9){
t9=!!(((W)(wi(v7)<wi(UINT64_C(160)))));
}
W t10=!!(t9); if(!t10){
W t11=!!(((W)(v5==UINT64_C(237)))); if(t11){
t11=!!(((W)(wi(v7)>=wi(UINT64_C(160)))));
}
t10=!!(t11);
}
W t12=!!(t10); if(!t12){
W t13=!!(((W)(v5==UINT64_C(240)))); if(t13){
t13=!!(((W)(wi(v7)<wi(UINT64_C(144)))));
}
t12=!!(t13);
}
W t14=!!(t12); if(!t14){
W t15=!!(((W)(v5==UINT64_C(244)))); if(t15){
t15=!!(((W)(wi(v7)>=wi(UINT64_C(144)))));
}
t14=!!(t15);
}
if(t14){
return ((UINT64_C(0)-UINT64_C(1)));
}
for(;;){
if(!(v6))break;
W t16=sys_byte(v1,v2);
if(((W)(((W)(t16&UINT64_C(192)))!=UINT64_C(128)))){
return ((UINT64_C(0)-UINT64_C(1)));
}
v2=((W)(v2+UINT64_C(1)));
v6=((W)(v6-UINT64_C(1)));
}
}
return (v4);
return 0;
}
static W w_fn_vs_valid(W v0){
W t0=w_fn_vs_count(v0);
W v1=t0;
W t1=w_fn_v_must(((W)(wi(v1)>=wi(UINT64_C(0)))),wc[132]);
(void)(t1);
return (v1);
return 0;
}
static W w_fn_vs_point(W v0){
W t0=!!(((W)(wi(v0)>=wi(UINT64_C(0))))); if(t0){
t0=!!(((W)(wi(v0)<=wi(UINT64_C(1114111)))));
}
W t1=!!(t0); if(t1){
W t2=!!(((W)(wi(v0)<wi(UINT64_C(55296))))); if(!t2){
t2=!!(((W)(wi(v0)>=wi(UINT64_C(57344)))));
}
t1=!!(t2);
}
W t3=w_fn_v_must(t1,wc[133]);
(void)(t3);
if(((W)(wi(v0)<wi(UINT64_C(128))))){
W t4=sys_state(UINT64_C(9));
W v1=t4;
if(v1){
W t5=sys_get(v1,v0);
W t6=w_fn_v_share(t5);
return (t6);
}
W t7=w_fn_v_block(UINT64_C(4),UINT64_C(1));
W v2=t7;
W t8=w_fn_v_store(v2,UINT64_C(0),v0);
(void)(t8);
return (v2);
}
W t9; if(((W)(wi(v0)<wi(UINT64_C(2048))))){
t9=UINT64_C(2);
}else{
W t10; if(((W)(wi(v0)<wi(UINT64_C(65536))))){
t10=UINT64_C(3);
}else{
t10=UINT64_C(4);
}
t9=t10;
}
W v3=t9;
W t11=w_fn_v_block(UINT64_C(4),v3);
W v4=t11;
W v5=((W)(v3-UINT64_C(1)));
for(;;){
if(!(((W)(wi(v5)>wi(UINT64_C(0))))))break;
W t12=w_fn_v_store(v4,v5,((W)(UINT64_C(128)|((W)(v0&UINT64_C(63))))));
(void)(t12);
v0=ws(v0,UINT64_C(6),1);
v5=((W)(v5-UINT64_C(1)));
}
W t13; if(((W)(v3==UINT64_C(2)))){
t13=UINT64_C(192);
}else{
W t14; if(((W)(v3==UINT64_C(3)))){
t14=UINT64_C(224);
}else{
t14=UINT64_C(240);
}
t13=t14;
}
W v6=t13;
W t15=w_fn_v_store(v4,UINT64_C(0),((W)(v6|v0)));
(void)(t15);
return (v4);
return 0;
}
static W w_fn_vs_slice(W v0,W v1,W v2,W v3){
W t0=w_fn_v_size(v0);
W v4=t0;
W t1=w_fn_v_offset(v1,v4,UINT64_C(1));
W v5=t1;
W t2; if(v3){
W t3=w_fn_v_limit(v2);
t2=((W)(v5+t3));
}else{
W t4=w_fn_v_offset(v2,v4,UINT64_C(1));
t2=t4;
}
W v6=t2;
W t5=!!(((W)(wi(v5)<=wi(v6)))); if(t5){
t5=!!(((W)(wi(v6)<=wi(v4))));
}
W t6=w_fn_v_must(t5,wc[134]);
(void)(t6);
W t7=w_fn_v_tag(v0);
if(((W)(t7==UINT64_C(5)))){
W t8=w_fn_v_seq(v0,v5,v6);
return (t8);
}
W t9=w_fn_v_raw(v0);
W t10=w_fn_v_copy(UINT64_C(4),t9,((W)(UINT64_C(32)+v5)),((W)(v6-v5)));
return (t10);
return 0;
}
static W w_fn_vs_find(W v0,W v1,W v2){
W t0=w_fn_v_string(v0);
W v3=t0;
W t1=w_fn_v_string(v1);
W v4=t1;
W t2=w_fn_v_size(v0);
W v5=t2;
W t3=w_fn_v_size(v1);
W v6=t3;
W t4=w_fn_v_limit(v2);
(void)(t4);
if(((W)(wi(v2)>wi(v5)))){
return ((UINT64_C(0)-UINT64_C(1)));
}
if(((W)(v6==UINT64_C(0)))){
return (v2);
}
W t5=sys_byte(v4,UINT64_C(32));
W v7=t5;
W v8=v2;
for(;;){
if(!(((W)(wi(v8)<=wi(((W)(v5-v6)))))))break;
W t6=sys_find(v3,((W)(UINT64_C(32)+v8)),((W)(((W)(((W)(v5-v6))-v8))+UINT64_C(1))),v7,UINT64_C(0));
W v9=t6;
if(((W)(wi(v9)<wi(UINT64_C(0))))){
return ((UINT64_C(0)-UINT64_C(1)));
}
v8=((W)(v8+v9));
W t7=!!(((W)(v6==UINT64_C(1)))); if(!t7){
W t8=sys_compare(v3,((W)(UINT64_C(32)+v8)),v4,UINT64_C(32),v6);
t7=!!(((W)(t8==UINT64_C(0))));
}
if(t7){
return (v8);
}
v8=((W)(v8+UINT64_C(1)));
}
return ((UINT64_C(0)-UINT64_C(1)));
return 0;
}
static W w_fn_vs_has(W v0,W v1){
W t0=w_fn_v_tag(v0);
W v2=t0;
if(((W)(v2==UINT64_C(6)))){
W t1=w_fn_vm_index(v0,v1);
return (((W)(wi(t1)>=wi(UINT64_C(0)))));
}
if(((W)(v2==UINT64_C(4)))){
W t2=w_fn_vs_find(v0,v1,UINT64_C(0));
return (((W)(wi(t2)>=wi(UINT64_C(0)))));
}
W t3=w_fn_v_check(v0,UINT64_C(5));
(void)(t3);
W v3=UINT64_C(0);
W t4=w_fn_v_size(v0);
W v4=t4;
for(;;){
if(!(((W)(wi(v3)<wi(v4)))))break;
W t5=w_fn_v_item(v0,v3);
W t6=w_fn_v_eq(t5,v1,UINT64_C(0));
if(t6){
return (UINT64_C(1));
}
v3=((W)(v3+UINT64_C(1)));
}
return (UINT64_C(0));
return 0;
}
static W w_fn_vs_split(W v0,W v1,W v2,W v3){
W t0=w_fn_v_string(v0);
W v4=t0;
W t1=w_fn_v_string(v1);
(void)(t1);
W t2=w_fn_v_size(v0);
W v5=t2;
W t3=w_fn_v_size(v1);
W v6=t3;
W t4=w_fn_v_must(((W)(v6!=UINT64_C(0))),wc[135]);
(void)(t4);
W t5; if(v2){
W t6=w_fn_v_block(UINT64_C(7),UINT64_C(0));
t5=t6;
}else{
W t7=w_fn_v_list();
t5=t7;
}
W v7=t5;
W v8=UINT64_C(0);
for(;;){
if(!(UINT64_C(1)))break;
W t8=w_fn_vs_find(v0,v1,v8);
W v9=t8;
W t9; if(((W)(wi(v9)<wi(UINT64_C(0))))){
t9=v5;
}else{
t9=v9;
}
W v10=t9;
if(v2){
W t10=w_fn_v_append_bytes(v7,v4,((W)(UINT64_C(32)+v8)),((W)(v10-v8)));
(void)(t10);
if(((W)(wi(v9)>=wi(UINT64_C(0))))){
W t11=w_fn_v_string(v3);
W t12=w_fn_v_size(v3);
W t13=w_fn_v_append_bytes(v7,t11,UINT64_C(32),t12);
(void)(t13);
}
}else{
W t14=w_fn_v_copy(UINT64_C(4),v4,((W)(UINT64_C(32)+v8)),((W)(v10-v8)));
W t15=w_fn_v_take(v7,t14);
(void)(t15);
}
if(((W)(wi(v9)<wi(UINT64_C(0))))){
break;
}
v8=((W)(v9+v6));
}
if(v2){
W t16=sys_put(ws(v7,UINT64_C(2),1),UINT64_C(0),UINT64_C(4));
(void)(t16);
}
return (v7);
return 0;
}
static W w_fn_vs_join(W v0,W v1){
W t0=w_fn_v_check(v0,UINT64_C(5));
(void)(t0);
W t1=w_fn_v_size(v0);
W v2=t1;
W t2=w_fn_v_block(UINT64_C(7),UINT64_C(0));
W v3=t2;
W v4=UINT64_C(0);
for(;;){
if(!(((W)(wi(v4)<wi(v2)))))break;
if(v4){
W t3=w_fn_v_string(v1);
W t4=w_fn_v_size(v1);
W t5=w_fn_v_append_bytes(v3,t3,UINT64_C(32),t4);
(void)(t5);
}
W t6=w_fn_v_item(v0,v4);
W v5=t6;
W t7=w_fn_v_string(v5);
W t8=w_fn_v_size(v5);
W t9=w_fn_v_append_bytes(v3,t7,UINT64_C(32),t8);
(void)(t9);
v4=((W)(v4+UINT64_C(1)));
}
W t10=sys_put(ws(v3,UINT64_C(2),1),UINT64_C(0),UINT64_C(4));
(void)(t10);
return (v3);
return 0;
}
static W w_fn_vs_span(W v0,W v1,W v2,W v3){
W t0=w_fn_v_raw(v0);
W v4=t0;
W t1=w_fn_v_raw(v2);
W v5=t1;
W t2=w_fn_v_size(v0);
W v6=t2;
W t3=w_fn_v_size(v2);
W t4=w_fn_v_must(((W)(t3==UINT64_C(256))),wc[136]);
(void)(t4);
W t5=w_fn_v_offset(v1,v6,UINT64_C(1));
W v7=t5;
for(;;){
W t6=!!(((W)(wi(v7)<wi(v6)))); if(t6){
W t7=sys_byte(v4,((W)(UINT64_C(32)+v7)));
W t8=sys_byte(v5,((W)(UINT64_C(32)+t7)));
t6=!!(((W)(((W)(t8!=UINT64_C(0)))==v3)));
}
if(!(t6))break;
v7=((W)(v7+UINT64_C(1)));
}
return (v7);
return 0;
}
static W w_fn_vs_tally(W v0,W v1,W v2,W v3){
W t0=w_fn_v_raw(v0);
W v4=t0;
W t1=w_fn_v_size(v0);
W v5=t1;
W t2=w_fn_v_offset(v1,v5,UINT64_C(1));
W v6=t2;
W t3=w_fn_v_offset(v2,v5,UINT64_C(1));
W v7=t3;
W t4=!!(((W)(wi(v6)<=wi(v7)))); if(t4){
t4=!!(((W)(wi(v3)>=wi(UINT64_C(0)))));
}
W t5=!!(t4); if(t5){
t5=!!(((W)(wi(v3)<=wi(UINT64_C(255)))));
}
W t6=w_fn_v_must(t5,wc[137]);
(void)(t6);
W v8=UINT64_C(0);
for(;;){
if(!(((W)(wi(v6)<wi(v7)))))break;
W t7=sys_byte(v4,((W)(UINT64_C(32)+v6)));
if(((W)(t7==v3))){
v8=((W)(v8+UINT64_C(1)));
}
v6=((W)(v6+UINT64_C(1)));
}
return (v8);
return 0;
}
static W w_fn_vs_bound(W v0,W v1,W v2){
W t0=w_fn_v_limit(v1);
(void)(t0);
W t1=w_fn_v_limit(v2);
(void)(t1);
W t2=w_fn_v_size(v0);
W t3=w_fn_v_must(((W)(wi(((W)(v1+v2)))<=wi(t2))),wc[138]);
(void)(t3);
return (UINT64_C(0));
return 0;
}
static W w_fn_vs_move(W v0,W v1,W v2,W v3,W v4){
W t0=w_fn_v_check(v0,UINT64_C(7));
(void)(t0);
W t1=w_fn_vs_bound(v0,v1,v4);
(void)(t1);
W t2=w_fn_vs_bound(v2,v3,v4);
(void)(t2);
W t3=w_fn_v_raw(v2);
W t4=sys_move(ws(v0,UINT64_C(2),1),((W)(UINT64_C(32)+v1)),t3,((W)(UINT64_C(32)+v3)),v4);
return (t4);
return 0;
}
static W w_fn_vs_pack(W v0,W v1){
W t0=!!(((W)(wi(v1)>=wi(UINT64_C(1))))); if(t0){
t0=!!(((W)(wi(v1)<=wi(UINT64_C(8)))));
}
W t1=w_fn_v_must(t0,wc[139]);
(void)(t1);
W t2=w_fn_v_block(UINT64_C(4),v1);
W v2=t2;
W v3=UINT64_C(0);
for(;;){
if(!(((W)(wi(v3)<wi(v1)))))break;
W t3=w_fn_v_store(v2,v3,((W)(v0&UINT64_C(255))));
(void)(t3);
v0=ws(v0,UINT64_C(8),1);
v3=((W)(v3+UINT64_C(1)));
}
return (v2);
return 0;
}
static W w_fn_vs_unpack(W v0,W v1,W v2){
W t0=!!(((W)(wi(v2)>=wi(UINT64_C(1))))); if(t0){
t0=!!(((W)(wi(v2)<=wi(UINT64_C(8)))));
}
W t1=w_fn_v_must(t0,wc[139]);
(void)(t1);
W t2=w_fn_vs_bound(v0,v1,v2);
(void)(t2);
W v3=UINT64_C(0);
W t3=w_fn_v_raw(v0);
W v4=t3;
for(;;){
if(!(((W)(wi(v2)>wi(UINT64_C(0))))))break;
v2=((W)(v2-UINT64_C(1)));
W t4=sys_byte(v4,((W)(((W)(UINT64_C(32)+v1))+v2)));
v3=((W)(ws(v3,UINT64_C(8),0)|t4));
}
return (v3);
return 0;
}
static W w_fn_vs_emit(W v0,W v1){
W t0=w_fn_v_string(v0);
W t1=w_fn_v_size(v0);
W t2=sys_emit(v1,t0,UINT64_C(32),t1);
return (t2);
return 0;
}
static W w_fn_vs_log(W v0,W v1){
W t0=w_fn_vn_scalar(v0);
W v2=t0;
W t1=w_fn_vs_emit(v2,v1);
(void)(t1);
W t2=w_fn_v_drop(v2);
(void)(t2);
W t3=sys_emit(v1,wc[17],UINT64_C(0),UINT64_C(1));
return (t3);
return 0;
}
static W w_fn_vo_less(W v0,W v1){
W t0=w_fn_v_tag(v0);
W v2=t0;
W t1=w_fn_v_tag(v1);
W v3=t1;
W t2=!!(((W)(v2==UINT64_C(4)))); if(t2){
t2=!!(((W)(v3==UINT64_C(4))));
}
if(t2){
W t3=w_fn_v_text_order(v0,v1);
return (((W)(wi(t3)<wi(UINT64_C(0)))));
}
W t4=!!(((W)(v2==UINT64_C(3)))); if(!t4){
t4=!!(((W)(v3==UINT64_C(3))));
}
if(t4){
W t5=w_fn_vn_bits(v0);
W t6=w_fn_vn_bits(v1);
W t7=sys_math(UINT64_C(60),t5,t6);
return (t7);
}
W t8=w_fn_v_number(v0);
W t9=w_fn_v_number(v1);
return (((W)(wi(t8)<wi(t9))));
return 0;
}
static W w_fn_vo_unary(W v0,W v1){
W t0=w_fn_v_byte(v0,UINT64_C(0));
W v2=t0;
if(((W)(v2==UINT64_C(33)))){
W t1=w_fn_v_truth(v1);
W t2=w_fn_v_bool(((W)(!t1)));
return (t2);
}
if(((W)(v2==UINT64_C(126)))){
W t3=w_fn_v_number(v1);
W t4=w_fn_v_int(((W)(~t3)));
return (t4);
}
W t5=w_fn_v_must(((W)(v2==UINT64_C(45))),wc[140]);
(void)(t5);
W t6=w_fn_v_tag(v1);
if(((W)(t6==UINT64_C(3)))){
W t7=w_fn_vn_bits(v1);
W t8=w_fn_vn_min();
W t9=w_fn_vn_real(((W)(t7^t8)));
return (t9);
}
W t10=w_fn_v_number(v1);
W t11=w_fn_vn_checked(UINT64_C(0),t10,UINT64_C(45));
W t12=w_fn_v_int(t11);
return (t12);
return 0;
}
static W w_fn_vo_binary(W v0,W v1,W v2){
W t0=w_fn_v_byte(v0,UINT64_C(0));
W v3=t0;
W t1=w_fn_v_size(v0);
W v4=t1;
if(((W)(v4==UINT64_C(2)))){
W t2=w_fn_v_byte(v0,UINT64_C(1));
W v5=t2;
W t3=!!(((W)(v3==UINT64_C(61)))); if(t3){
t3=!!(((W)(v5==UINT64_C(61))));
}
if(t3){
W t4=w_fn_v_eq(v1,v2,UINT64_C(0));
W t5=w_fn_v_bool(t4);
return (t5);
}
W t6=!!(((W)(v3==UINT64_C(33)))); if(t6){
t6=!!(((W)(v5==UINT64_C(61))));
}
if(t6){
W t7=w_fn_v_eq(v1,v2,UINT64_C(0));
W t8=w_fn_v_bool(((W)(!t7)));
return (t8);
}
W t9=!!(((W)(v3==UINT64_C(60)))); if(t9){
t9=!!(((W)(v5==UINT64_C(61))));
}
if(t9){
W t10=w_fn_vo_less(v2,v1);
W t11=w_fn_v_bool(((W)(!t10)));
return (t11);
}
W t12=!!(((W)(v3==UINT64_C(62)))); if(t12){
t12=!!(((W)(v5==UINT64_C(61))));
}
if(t12){
W t13=w_fn_vo_less(v1,v2);
W t14=w_fn_v_bool(((W)(!t13)));
return (t14);
}
W t15=!!(((W)(v3==UINT64_C(60)))); if(!t15){
t15=!!(((W)(v3==UINT64_C(62))));
}
W t16=!!(t15); if(t16){
t16=!!(((W)(v5==v3)));
}
W t17=w_fn_v_must(t16,wc[141]);
(void)(t17);
}else{
W t18=w_fn_v_must(((W)(v4==UINT64_C(1))),wc[142]);
(void)(t18);
if(((W)(v3==UINT64_C(60)))){
W t19=w_fn_vo_less(v1,v2);
W t20=w_fn_v_bool(t19);
return (t20);
}
if(((W)(v3==UINT64_C(62)))){
W t21=w_fn_vo_less(v2,v1);
W t22=w_fn_v_bool(t21);
return (t22);
}
}
W t23=w_fn_v_tag(v1);
W v6=t23;
W t24=w_fn_v_tag(v2);
W v7=t24;
W t25=!!(((W)(v3==UINT64_C(43)))); if(t25){
W t26=!!(((W)(v6==UINT64_C(4)))); if(!t26){
W t27=!!(((W)(v6==UINT64_C(5)))); if(t27){
t27=!!(((W)(v7==UINT64_C(5))));
}
t26=!!(t27);
}
t25=!!(t26);
}
if(t25){
W t28=w_fn_v_cat(v1,v2);
return (t28);
}
W t29=!!(((W)(v6==UINT64_C(3)))); if(!t29){
t29=!!(((W)(v7==UINT64_C(3))));
}
if(t29){
W t30=w_fn_v_must(((W)(v4==UINT64_C(1))),wc[143]);
(void)(t30);
W t31=w_fn_vn_bits(v1);
W t32=w_fn_vn_bits(v2);
W t33=sys_math(v3,t31,t32);
W t34=w_fn_vn_real(t33);
return (t34);
}
W t35=w_fn_v_number(v1);
W t36=w_fn_v_number(v2);
W t37=w_fn_vn_checked(t35,t36,v3);
W t38=w_fn_v_int(t37);
return (t38);
return 0;
}
