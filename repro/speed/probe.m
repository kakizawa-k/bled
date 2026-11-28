xs = dlmread('inputs.txt');
weights = 1 + mod((0:numel(xs)-1)',127);
for r=1:10
    t = tic(); total = 0;
    for j=1:100
        total = total + sum(weights(freeFee(xs)));
    endfor
    printf('B %.0f %.0f\n',toc(t)*1e9/100,total/100);
endfor
