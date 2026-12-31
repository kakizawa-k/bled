file(WRITE "${work}/trial.json" [=[
{"rate":{"tokens":3,"period_ms":1000,"burst":2},
"requests":[{"at":0,"weight":2},{"at":0},{"at":333},{"at":334},{"at":10},{"at":0,"key":1},{"at":0,"weight":3}]}
]=])
want(0 "${BC}" http rate trial.json --out decisions.json)
want(0 "${VM}" "${IMAGE}" http rate trial.json --compare decisions.json)
file(READ "${work}/decisions.json" trial)
string(JSON allowed GET "${trial}" counts allowed)
string(JSON too_big GET "${trial}" counts exceeds_burst)
string(JSON wait GET "${trial}" results 2 retry_after_ms)
string(JSON base GET "${trial}" results 4 base_ms)
if(NOT allowed EQUAL 3 OR NOT too_big EQUAL 1 OR NOT wait EQUAL 1 OR NOT base EQUAL 334)
  message(FATAL_ERROR "Rate rounding, key separation or backward time differed")
endif()
file(APPEND "${work}/decisions.json" "X")
want(2 "${BC}" http rate trial.json --compare decisions.json)
file(WRITE "${work}/rule.json" [=[{"tokens":1,"period_ms":1001,"burst":1}]=])
file(WRITE "${work}/events.json" [=[
[{"kind":"open","at":0,"slot":1},{"kind":"open","at":0,"slot":2},
{"kind":"data","at":0,"slot":1,"text":"GET /nowhere HTTP/1.1\r\nHost: bled.test\r\n\r\n"},
{"kind":"data","at":0,"slot":2,"text":"HEAD /nowhere HTTP/1.1\r\nHost: bled.test\r\n\r\n"},
{"kind":"data","at":1001,"slot":1,"text":"GET /nowhere HTTP/1.1\r\nHost: bled.test\r\n\r\n"}]
]=])
want(0 "${BC}" http events "${examples}/notes" --events events.json --rate rule.json)
string(JSON first GET "${result}" log 0 result status)
string(JSON second GET "${result}" log 1 result status)
string(JSON wire GET "${result}" log 1 result response)
string(JSON last GET "${result}" log 2 result status)
string(JSON limited GET "${result}" rate limited)
if(NOT first EQUAL 404 OR NOT second EQUAL 429 OR NOT last EQUAL 404 OR NOT limited EQUAL 1
   OR NOT wire MATCHES "Retry-After: 2" OR wire MATCHES "request rate exceeded")
  message(FATAL_ERROR "Unexpected global policy or HEAD response")
endif()
file(WRITE "${work}/bad.json" [=[{"unlimited":true,"burst":1}]=])
want(2 "${BC}" http events "${examples}/notes" --events events.json --rate bad.json)
require_error("rate: sole unlimited")
