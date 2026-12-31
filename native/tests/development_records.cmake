# Each recorded value must match a fresh VM invocation. The comparison
# reads the aggregate from this invocation and uses no previous run.
set(replay_records ON)
include("${here}/development.cmake")