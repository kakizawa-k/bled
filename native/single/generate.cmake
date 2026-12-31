cmake_minimum_required(VERSION 3.20)
string(RANDOM LENGTH 18 nonce)
set(code "${GEN}/compiler-${nonce}.c")
set(word "${GEN}/values-${nonce}.inc")
execute_process(COMMAND "${DRIVER}" standalone source --source-dir "${ROOT}/src" --data-dir "${DATA}" --out "${code}"
  COMMAND_ERROR_IS_FATAL ANY)
execute_process(COMMAND "${DRIVER}" runtime values "${ROOT}/values/src" --out "${word}"
  COMMAND_ERROR_IS_FATAL ANY)
file(RENAME "${word}" "${GEN}/values.inc")
file(RENAME "${code}" "${GEN}/program.c")
