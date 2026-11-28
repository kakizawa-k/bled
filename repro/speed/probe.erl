-module(probe).
-export([run/0]).
run() ->
    {ok, Data} = file:read_file("inputs.txt"),
    Xs = lists:zip(lists:seq(0,4095), [binary_to_integer(S) || S <- binary:split(Data, <<"\n">>, [global]), S /= <<>>]),
    lists:foreach(fun(_) ->
        T = erlang:monotonic_time(nanosecond),
        Sum = lists:foldl(fun({I,X},A) -> case fee:free(X) of true -> A+1+I rem 127; false -> A end end,0,Xs),
        io:format("B ~B ~B~n",[erlang:monotonic_time(nanosecond)-T,Sum])
    end,lists:seq(1,10)).
