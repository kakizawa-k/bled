@@SOURCE@@
:- use_module(library(readutil)).
probe :-
    read_file_to_string('inputs.txt', Text, []),
    split_string(Text, "\n", "\n", Parts), maplist(number_string, Xs, Parts),
    forall(between(1,10,_), (get_time(T), fold(Xs,0,0,S), get_time(U),
                             Ns is round((U-T)*1.0e9), format('B ~d ~d~n',[Ns,S]))).
fold([],_,S,S).
fold([X|Xs],I,A,S) :- (free(X) -> B is A+1+I mod 127 ; B=A), J is I+1, fold(Xs,J,B,S).
