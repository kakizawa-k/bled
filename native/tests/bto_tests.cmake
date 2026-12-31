# No user tool (including main) is executed in the host filesystem.
file(MAKE_DIRECTORY "${work}/suite")
file(WRITE "${work}/suite/b.bled" [=[fn test_second() {
    require(!exists("created.bin"),"test state leaked");
    require(read("binary")==pack(65280,2),"binary data");
    let rejected=attempt reject();
    require(rejected=={"ok":false,"error":"denied"},"wrong rejection");
}
fn reject() { fail("denied"); }
]=])
file(WRITE "${work}/suite/a.bled" [=[fn test_first() {
    require(read("tree/item")=="hello","contents");
    mkdir("temp");write("temp/result","virtual");
    require(read("temp/result")=="virtual","round trip");
    write("created.bin","only virtual");
    print("discarded by runner");
}
]=])
file(WRITE "${work}/fixtures.json" [=[{"tree/item":"hello","binary":{"hex":"00ff"}}]=])
set(job bto test --source-dir suite --files fixtures.json)
want(0 "${BC}" ${job} --out report.json)
set(doc "${result}")
foreach(key IN ITEMS discovered selected executed assertions virtual synthetic_main tests_passed approved independently_verified)
  string(JSON ${key} GET "${doc}" ${key})
endforeach()
string(JSON first GET "${doc}" details 0 name)
string(JSON second GET "${doc}" details 1 name)
string(JSON created GET "${doc}" details 0 outputs)
if(NOT virtual OR NOT synthetic_main OR NOT tests_passed OR approved OR independently_verified OR
   NOT discovered EQUAL 2 OR NOT selected EQUAL 2 OR NOT executed EQUAL 2 OR NOT assertions EQUAL 5 OR
   NOT first STREQUAL test_first OR NOT second STREQUAL test_second OR NOT created EQUAL 3)
  message(FATAL_ERROR "Unexpected Bled tool test results")
endif()
want(0 "${VM}" "${IMAGE}" ${job} --compare report.json)
want(0 "${BC}" bto test suite/a.bled suite/b.bled --files fixtures.json --compare report.json)
want(2 "${BC}" ${job} --out report.json)
want(2 "${BC}" ${job} --compare report.json --out extra.json)
want(0 "${BC}" ${job} --only test_second)
string(JSON count GET "${result}" selected)
string(JSON selected_test GET "${result}" details 0 name)
if(NOT count EQUAL 1 OR NOT selected_test STREQUAL test_second)
  message(FATAL_ERROR "Wrong filtered test")
endif()
want(2 "${BC}" ${job} --only test_secon)
want(2 "${BC}" bto test suite/a.bled --source-dir suite)
want(2 "${BC}" bto test --source-dir suite --fuel 0)
want(2 "${BC}" bto test --source-dir suite --fuel 1000001)
want(2 "${BC}" bto test suite/a.bled --fuel 1 --fuel 2)
want(2 "${BC}" ${job} --list)
file(WRITE "${work}/bugs.bled" [=[fn main(_args) { fail("main should never run"); }
fn test_constant() { require(true,"trivial"); }
fn test_discard() { attempt reject();require(size("a")==1,"length"); }
fn reject() { fail("stop"); }
fn test_empty() { return null; }
fn test_early() { if exists("flag") { return 0; }require(!exists("flag"),"flag"); }
fn test_failed() { let n=13;require(n==12,"wrong count"); }
fn test_good() { require(size("a")==1,"length"); }
fn test_loop() { require(size("a")==1,"length");while true {} }
fn test_missing() { let data=read("fixtures.json");require(size(data)>0,"blank"); }
fn test_return() { require(2+2==4,"arithmetic");return 1; }
]=])
want(0 "${BC}" bto test bugs.bled --list)
string(JSON listed GET "${result}" counts listed)
string(JSON evaluated GET "${result}" executed)
string(JSON steps GET "${result}" steps)
string(JSON passed GET "${result}" tests_passed)
if(NOT listed EQUAL 9 OR NOT evaluated EQUAL 0 OR NOT steps EQUAL 0 OR passed)
  message(FATAL_ERROR "Listing executed tests or claimed a pass")
endif()
want(1 "${BC}" bto test bugs.bled --fuel 500 --out bugs.json)
set(doc "${result}")
foreach(key IN ITEMS passed failed invalid error)
  string(JSON ${key} GET "${doc}" counts ${key})
endforeach()
string(JSON label GET "${doc}" details 1 issues 0 code)
string(JSON fail_msg GET "${doc}" details 4 error)
string(JSON loop_msg GET "${doc}" details 6 error)
string(JSON outer_msg GET "${doc}" details 7 error)
string(JSON rc_msg GET "${doc}" details 8 error)
if(NOT passed EQUAL 1 OR NOT failed EQUAL 2 OR NOT invalid EQUAL 4 OR NOT error EQUAL 2 OR
    NOT label STREQUAL TL04 OR NOT fail_msg STREQUAL "wrong count" OR NOT loop_msg MATCHES "fuel exhausted" OR
    NOT outer_msg STREQUAL "virtual input unavailable" OR NOT rc_msg MATCHES "return null or 0")
  message(FATAL_ERROR "Broken tests did not fail as expected")
endif()
want(1 "${VM}" "${IMAGE}" bto test bugs.bled --fuel 500 --compare bugs.json)
want(0 "${BC}" bto test bugs.bled --only test_good)
want(2 "${BC}" bto test bugs.bled --only test_good --compare bugs.json)
want(1 "${BC}" bto test bugs.bled --only test_good --fuel 1)
file(WRITE "${work}/bad.bled" "fn test_wrong(x) { require(x,\"x\"); }")
want(2 "${BC}" bto test bad.bled)
file(WRITE "${work}/bad.bled" "fn main(_args) { return 0; }")
want(2 "${BC}" bto test bad.bled)
file(WRITE "${work}/bad.bled" "fn test_() { require(size(\"x\")==1,\"x\"); }")
want(2 "${BC}" bto test bad.bled)
file(WRITE "${work}/bad.json" [=[{"../outer":"text"}]=])
want(2 "${BC}" bto test bugs.bled --only test_good --files bad.json)
if(EXISTS "${work}/created.bin" OR EXISTS "${work}/temp" OR EXISTS "${work}/extra.json")
  message(FATAL_ERROR "Leaked virtual output")
endif()
