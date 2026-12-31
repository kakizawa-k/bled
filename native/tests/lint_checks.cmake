# Analyze syntax without evaluating even a single source statement.
file(MAKE_DIRECTORY "${work}/good")
file(WRITE "${work}/good/clean.bled" [=[fn test_routes(items) {
    if size(items)>0 {
        require(items[0]=="ok","unexpected argument");
        return 1;
    } else if size(items)==0 {
        require(!items,"unexpected items");
    } else { require(size(items)>1,"condition"); }
    return 0;
}
fn test_nested(items) {
    for item in items {
        if !item { continue; }
        for inside in item { if inside { break; } }
        break;
    }
    require(size(items)>=0,"size");
    return 2;
}
fn test_after(x) {
    if x { require(x,"x"); }
    require(x==true,"x");
}
fn identity(input) { return input; }
fn main(args) {
    let _reserved=42;
    let copy=args;
    if args { let copy=7; print(text(copy)); }
    for _ignored in args { break; }
    let result=attempt identity(copy);
    test_nested([]);
    test_after(true);
    test_routes(args);
    print(text(result));
    return 0;
}
]=])
file(WRITE "${work}/bad.bled" [=[fn helper(v) { return v; }
fn gone(z) { return gone(z); }
fn reached_only_in_dead() { return 2; }
fn test_partial(p) {
    if p { require(p,"sample-private-value"); } else { return 1; }
    return 0;
}
fn test_constant() {
    require(true,"sample-private-value");
    return 0;
}
fn test_loop(items) {
    for value in items {
        require(value,"loop");
        break;
        value+1;
    }
    return 0;
}
fn test_return_in_loop(xs) {
    for x in xs { if x { return 1; } }
    require(size(xs)==0,"empty");
}
fn no_fallthrough(item) {
    if item { return 1; } else { fail("not executed"); }
    reached_only_in_dead();
    return 9;
}
fn main(
    args
) {
    let copy=args;
    let discard_me=1;
    discard_me=3;
    let original=0;
    if args { let original=1; print(text(original)); }
    for ignored in args { continue; 44; }
    attempt helper(copy);
    size(args);
    [1,2,3];
    helper(0);
    test_partial(1);
    test_constant();
    test_loop([true]);
    test_return_in_loop([]);
    no_fallthrough(true);
    write("must-not-run","sample-private-value");
    return 0;
}
]=])
file(SHA256 "${work}/bad.bled" before)
want(0 "${BC}" lint tool --source-dir good --strict --out clean.json)
string(JSON clean GET "${result}" clean)
string(JSON reachable GET "${result}" reachable)
string(JSON tests GET "${result}" tests)
if(NOT clean OR NOT reachable EQUAL 5 OR NOT tests EQUAL 3)
  message(FATAL_ERROR "Clean tool: ${result}")
endif()
want(0 "${VM}" "${IMAGE}" lint tool good/clean.bled --strict --compare clean.json)
want(0 "${BC}" lint tool bad.bled --out found.json)
set(first "${result}")
foreach(field IN ITEMS files functions reachable tests clean executed approved modified)
  string(JSON ${field} GET "${first}" ${field})
endforeach()
if(NOT files EQUAL 1 OR NOT functions EQUAL 9 OR NOT reachable EQUAL 7 OR NOT tests EQUAL 4 OR
   clean OR executed OR approved OR modified OR first MATCHES "sample-private-value" OR EXISTS "${work}/must-not-run")
  message(FATAL_ERROR "Unexpected lint summary")
endif()
string(JSON count LENGTH "${first}" findings)
if(NOT count EQUAL 16)
  message(FATAL_ERROR "Expected 16 findings: ${first}")
endif()
set(wanted TL05:4:test_partial:test_partial
    TL06:9:test_constant:require
    TL05:8:test_constant:test_constant
    TL01:16:test_loop:drop
    TL05:12:test_loop:test_loop
    TL05:20:test_return_in_loop:test_return_in_loop
    TL01:26:no_fallthrough:drop
    TL01:37:main:drop
    TL04:38:main:helper
    TL03:39:main:host
    TL03:40:main:list
    TL02:33:main:discard_me
    TL02:35:main:original
    TL02:37:main:ignored
    TL07:2:gone:gone
    TL07:3:reached_only_in_dead:reached_only_in_dead)
set(got "")
foreach(i RANGE 0 15)
  foreach(field IN ITEMS code file line function name)
    string(JSON ${field} GET "${first}" findings ${i} ${field})
  endforeach()
  if(NOT file STREQUAL "bad.bled")
    message(FATAL_ERROR "Incorrect file")
  endif()
  list(APPEND got "${code}:${line}:${function}:${name}")
endforeach()
if(NOT got STREQUAL wanted)
  message(FATAL_ERROR "Incorrect findings ${got}")
endif()
want(1 "${VM}" "${IMAGE}" lint tool bad.bled --strict --compare found.json)
if(NOT first STREQUAL result)
  message(FATAL_ERROR "Strict mode changed output")
endif()
file(SHA256 "${work}/found.json" original)
want(2 "${BC}" lint tool good/clean.bled --out found.json)
file(SHA256 "${work}/found.json" now)
if(NOT original STREQUAL now)
  message(FATAL_ERROR "Existing report overwritten")
endif()
string(JSON bad_plan SET "${first}" findings 0 line 12)
file(WRITE "${work}/changed.json" "${bad_plan}\n")
want(2 "${BC}" lint tool bad.bled --compare changed.json)
want(2 "${BC}" lint tool bad.bled --compare found.json --out conflict.json)
want(2 "${BC}" lint tool --strict --strict)
want(2 "${BC}" lint tool)
want(2 "${BC}" lint tool bad.bled --source-dir good)
want(2 "${BC}" lint tool --source-dir good --unknown)
file(WRITE "${work}/error.bled" [=[fn main(args) { nope("private-test-literal"); }]=])
want(2 "${BC}" lint tool error.bled)
require_error("unknown function nope")
if(reason MATCHES "private-test-literal")
  message(FATAL_ERROR "Leaked argument")
endif()
file(WRITE "${work}/error.bled" [=[fn main(args) { let x "private-test-literal"; }]=])
want(2 "${BC}" lint tool error.bled)
if(reason MATCHES "private-test-literal")
  message(FATAL_ERROR "Leaked syntax")
endif()
file(WRITE "${work}/first.bled" "fn one(x) { return two(x); }\n")
file(WRITE "${work}/second.bled" "fn two(x) { return one(x); }\nfn main(_args) { return 0; }\n")
want(1 "${BC}" lint tool first.bled second.bled --strict)
string(JSON unreachable GET "${result}" counts TL07)
string(JSON callsites GET "${result}" reachable)
if(NOT unreachable EQUAL 2 OR NOT callsites EQUAL 1)
  message(FATAL_ERROR "Unexpected recursion reachability")
endif()
want(0 "${BC}" lint tool first.bled second.bled --entry one --strict)
string(JSON extra GET "${result}" reachable)
if(NOT extra EQUAL 3)
  message(FATAL_ERROR "Extra entry did not reach the other function")
endif()
want(2 "${BC}" lint tool first.bled second.bled --entry main)
want(2 "${BC}" lint tool first.bled second.bled --entry one --entry one)
want(2 "${BC}" lint tool first.bled second.bled --entry missing)
file(SHA256 "${work}/bad.bled" after)
if(NOT before STREQUAL after OR EXISTS "${work}/must-not-run" OR EXISTS "${work}/conflict.json")
  message(FATAL_ERROR "Lint input or directory changed")
endif()

file(WRITE "${work}/params.bled" [=[fn test_maybe(x) {
    if x { fail("stop"); }
    require(x,"x");
}
fn main(
    unused_input
) {
    test_maybe(false);
    return 0;
}
]=])
want(1 "${BC}" lint tool params.bled --strict)
string(JSON line GET "${result}" findings 1 line)
string(JSON param GET "${result}" findings 1 name)
string(JSON branch GET "${result}" findings 0 code)
if(NOT line EQUAL 6 OR NOT param STREQUAL "unused_input" OR NOT branch STREQUAL "TL05")
  message(FATAL_ERROR "Wrong declaration location or unchecked path")
endif()

file(WRITE "${work}/optional.bled" [=[fn test_maybe_once(x) {
    if x { require(x,"positive"); }
    return 0;
}
fn main(args) { return test_maybe_once(args); }
]=])
want(1 "${BC}" lint tool optional.bled --strict)
string(JSON count LENGTH "${result}" findings)
string(JSON code GET "${result}" findings 0 code)
string(JSON label GET "${result}" findings 0 function)
if(NOT count EQUAL 1 OR NOT code STREQUAL "TL05" OR NOT label STREQUAL "test_maybe_once")
  message(FATAL_ERROR "Missing one-sided check")
endif()
