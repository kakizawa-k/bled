var
  probeFile: Text;
  xs: array[0..4095] of Integer;
  r, j, i, total: Integer;
  started, elapsed: QWord;
initialization
  Assign(probeFile, 'inputs.txt'); Reset(probeFile);
  for i := 0 to High(xs) do ReadLn(probeFile, xs[i]);
  Close(probeFile);
  for r := 1 to 10 do begin
    total := 0; started := GetTickCount64;
    for j := 1 to 500 do
      for i := 0 to High(xs) do
        if FreeFee(xs[i]) then total := total + 1 + i mod 127;
    elapsed := GetTickCount64 - started;
    WriteLn('B ', elapsed * 1000000 div 500, ' ', total div 500);
  end;
end.
