# Exercise each record boundary, one-field empty strings and quoted newlines.
string(ASCII 239 187 191 bom)
# The platform C runtime may translate LF and already-formed CRLF.
# Let Bled write byte-exact mixed endings, including embedded newlines.
file(WRITE "${work}/csv-fixtures.bled" [=[
fn main(args) {
    let bom=chr(65279);
    write("in.csv",""+bom+"id,title,price\r\n01,\"A,\"\"B\"\"\",0\r02,\"xy\r\nz\",3\n03,日本,4");
    write("odd.csv","\n\"\"\r\""+bom+"\"\r\n,\r\nx,");
    write("begin.json","[[\""+bom+"first\"],[\"last\"]]\n");
    write("broken-0.csv","z,\"ab\r\nc\"z");
    write("broken-1.csv","id,id\n0,1");
    write("broken-2.csv","x,y\nq");
    write("broken-3.csv","x,y\rnew,abc\"");
    write("broken-4.csv","x,y\nnew,\"abc");
    return 0;
}
]=])
want(0 "${BC}" build-tool csv-fixtures.bled --out csv-fixtures.bto)
want(0 "${VM}" csv-fixtures.bto)
want(0 "${BC}" text csv in.csv --header --out rows.json)
string(JSON n GET "${result}" rows)
string(JSON count GET "${result}" fields)
string(JSON digest GET "${result}" sha256)
file(SHA256 "${work}/rows.json" actual)
if(NOT n EQUAL 4 OR NOT count EQUAL 12 OR NOT digest STREQUAL actual)
  message(FATAL_ERROR "unexpected shape")
endif()
file(READ "${work}/rows.json" rows)
set(expected "[[\"id\",\"title\",\"price\"],[\"01\",\"A,\\\"B\\\"\",\"0\"],[\"02\",\"xy\\r\\nz\",\"3\"],[\"03\",\"日本\",\"4\"]]\n")
if(NOT rows STREQUAL expected)
  message(FATAL_ERROR "decoded table differs ${rows}")
endif()
want(0 "${VM}" "${IMAGE}" text csv in.csv --header --compare rows.json)
want(0 "${BC}" text csv-write rows.json --header --out canonical.csv)
want(0 "${VM}" "${IMAGE}" text csv-write rows.json --header --compare canonical.csv)
want(0 "${BC}" text csv canonical.csv --header --compare rows.json)
want(0 "${BC}" text csv-write rows.json --header --tsv --out rows.tsv)
want(0 "${BC}" text csv rows.tsv --header --tsv --compare rows.json)
want(0 "${BC}" text csv odd.csv --out odd.json)
file(READ "${work}/odd.json" odd)
if(NOT odd STREQUAL "[[],[\"\"],[\"${bom}\"],[\"\",\"\"],[\"x\",\"\"]]\n")
  message(FATAL_ERROR "empty record confusion ${odd}")
endif()
want(0 "${BC}" text csv-write begin.json --out beginning.csv)
want(0 "${BC}" text csv beginning.csv --compare begin.json)
file(WRITE "${work}/empty.csv" "")
want(0 "${BC}" text csv empty.csv --out empty.json)
want(0 "${BC}" text csv-write empty.json --compare empty.csv)
want(2 "${BC}" text csv empty.csv --header --out bad.json)
require_error("missing header")
configure_file("${work}/broken-0.csv" "${work}/broken.csv" COPYONLY)
want(2 "${BC}" text csv broken.csv --out bad.json)
require_error("text after quote at line 2, byte 10")
configure_file("${work}/broken-1.csv" "${work}/broken.csv" COPYONLY)
want(2 "${BC}" text csv broken.csv --header --out bad.json)
require_error("repeated header")
configure_file("${work}/broken-2.csv" "${work}/broken.csv" COPYONLY)
want(2 "${BC}" text csv broken.csv --header --out bad.json)
require_error("row width")
configure_file("${work}/broken-3.csv" "${work}/broken.csv" COPYONLY)
want(2 "${BC}" text csv broken.csv --out bad.json)
require_error("bare quote at line 2, byte 12")
configure_file("${work}/broken-4.csv" "${work}/broken.csv" COPYONLY)
want(2 "${BC}" text csv broken.csv --out bad.json)
require_error("unclosed quote at line 2, byte 9")
file(WRITE "${work}/wrong.json" "[[1]]")
want(2 "${BC}" text csv-write wrong.json --out bad.csv)
require_error("expected strings")
want(2 "${BC}" text csv in.csv --out rows.json)
want(2 "${BC}" text csv in.csv --out bad.json --compare rows.json)
want(2 "${BC}" text csv in.csv --compare odd.json)
require_error("comparison differs")
want(2 "${BC}" text csv-write rows.json --tsv --out bad.csv)
file(SHA256 "${work}/rows.json" after)
if(EXISTS "${work}/bad.csv" OR EXISTS "${work}/bad.json" OR NOT after STREQUAL actual)
  message(FATAL_ERROR "unexpected change after refusal")
endif()