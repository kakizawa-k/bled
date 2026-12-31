want(2 "${BC}" dev views missing --out bad.json)
require_error("expected 26 reports")
file(MAKE_DIRECTORY "${work}/partial")
foreach(key IN ITEMS op_0000000a01 op_0000000a02 op_0000000a03 op_0000000a04 op_0000000a05 op_0000000a06
    op_0000000c01 op_0000000c02 op_0000000c03 op_0000000c04 op_0000000c05 op_0000000c06 op_0000000c07
    op_0000000c08 op_0000000c09 op_0000000c0a op_0000000c0b op_0000000c0c op_0000000c0d op_0000000c0e
    columns shapes growth roundtrip edits view-faults)
  file(WRITE "${work}/partial/${key}.json" "{}")
endforeach()
want(2 "${VM}" "${IMAGE}" dev views partial --root "${here}/../.." --out bad.json)
require_error("noncanonical report")
file(CONFIGURE OUTPUT "${work}/partial/op_0000000a01.json" CONTENT "{}\n" NEWLINE_STYLE UNIX)
want(2 "${BC}" dev views partial --root "${here}/../.." --out bad.json)
if(EXISTS "${work}/bad.json")
  message(FATAL_ERROR "Invalid reports created an output")
endif()
