# This compiler-only install is intentionally self-contained. No build files,
# intermediate images, C sources or Bled interpreter are needed in a kit.
install(FILES "${S}/README.md" "${S}/README.ja.md" "${S}/NOTICE" "${S}/../LICENSE" DESTINATION .)
install(FILES "${S}/NOTICE" "${S}/../LICENSE" "${S}/licenses/Blood-MIT.txt" DESTINATION licenses)
install(FILES "${S}/../NOTICE" DESTINATION licenses RENAME Bled-NOTICE)
install(DIRECTORY "${S}/docs/" DESTINATION docs FILES_MATCHING PATTERN "*.md")
install(DIRECTORY "${S}/src/" DESTINATION src FILES_MATCHING PATTERN "*.bled")
install(DIRECTORY "${S}/values/src/" DESTINATION values/src FILES_MATCHING PATTERN "*.bled")
install(DIRECTORY "${S}/tests/" DESTINATION tests FILES_MATCHING PATTERN "*.json" PATTERN "*.bled" PATTERN "*.blib" PATTERN "*.txt" PATTERN "CMakeLists.txt" EXCLUDE)
install(DIRECTORY "${S}/library/" DESTINATION library FILES_MATCHING PATTERN "*.blg" PATTERN "*.blib" PATTERN "*.json" PATTERN "*.html")
install(DIRECTORY "${data_dir}/schemas/" DESTINATION schemas)
set(services "")
foreach(example notes tickets)
  file(GLOB public_inputs CONFIGURE_DEPENDS "${S}/../examples/${example}/*.json" "${S}/../examples/${example}/figures/*.json")
  set(svc "${D}/examples/${example}.bled")
  list(APPEND services "${svc}")
  add_custom_command(OUTPUT "${svc}"
    COMMAND "${CMAKE_COMMAND}" "-DBC=${system_program}" "-DSOURCE=${S}/../examples/${example}"
    "-DOUTPUT=${svc}" -P "${S}/bootstrap/example.cmake"
    DEPENDS system_compiler "${system_program}" ${public_inputs} "${S}/bootstrap/example.cmake" VERBATIM)
  install(FILES "${svc}" DESTINATION examples)
endforeach()
add_custom_target(system_examples ALL DEPENDS ${services})
