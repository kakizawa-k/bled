# Install the relocatable kit from either a clean source distribution or a
# previously installed kit. Only the standalone project includes this file.
install(FILES "${S}/README.md" "${S}/README.ja.md" "${S}/NOTICE" DESTINATION .)
install(DIRECTORY "${S}/docs/" DESTINATION docs FILES_MATCHING PATTERN "*.md")
install(DIRECTORY "${S}/src/" DESTINATION src FILES_MATCHING PATTERN "*.bled")
install(DIRECTORY "${S}/words/" DESTINATION words FILES_MATCHING PATTERN "CMakeLists.txt" PATTERN "*.cmake")
install(DIRECTORY "${S}/values/" DESTINATION values FILES_MATCHING PATTERN "*.bled" PATTERN "*.h"
  PATTERN "*.c" PATTERN "*.map" PATTERN "CMakeLists.txt" PATTERN "*.cmake")
install(DIRECTORY "${S}/tests/" DESTINATION tests FILES_MATCHING
  PATTERN "*.json" PATTERN "*.bled" PATTERN "*.blib" PATTERN "*.txt" PATTERN "*.c")
foreach(name browser.html units.blib bytes.blib patterns.json targets.json rules.json
             observations.json shared.blib fragments.blg surface.blg)
  install(FILES "${S}/library/${name}" DESTINATION library)
endforeach()
if(EXISTS "${S}/licenses/NOTICE" AND EXISTS "${S}/licenses/Bled-NOTICE")
  install(FILES "${S}/LICENSE" DESTINATION .)
  install(FILES "${S}/examples/notes.bled" "${S}/examples/tickets.bled" DESTINATION examples)
  set(schema_dir "${S}/schemas")
else()
  install(FILES "${S}/../LICENSE" DESTINATION .)
  if(NOT words_initial)
    include("${S}/bootstrap/data.cmake")
  endif()
  set(schema_dir "${data_dir}/schemas")
  set(service_examples "")
  foreach(example notes tickets)
    file(GLOB public_inputs CONFIGURE_DEPENDS "${S}/../examples/${example}/*.json"
      "${S}/../examples/${example}/figures/*.json")
    set(svc "${D}/examples/${example}.bled")
    list(APPEND service_examples "${svc}")
    add_custom_command(OUTPUT "${svc}"
      COMMAND "${CMAKE_COMMAND}" "-DBC=$<TARGET_FILE:bledc-words>" "-DSOURCE=${S}/../examples/${example}"
        "-DOUTPUT=${svc}" -P "${S}/bootstrap/example.cmake"
      DEPENDS bledc-words ${public_inputs} "${S}/bootstrap/example.cmake" VERBATIM)
    install(FILES "${svc}" DESTINATION examples)
  endforeach()
  add_custom_target(words_examples ALL DEPENDS ${service_examples})
endif()
foreach(schema common contract flow whole)
  install(FILES "${schema_dir}/${schema}.json" DESTINATION schemas)
endforeach()
