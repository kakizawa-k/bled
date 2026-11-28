with Ada.Text_IO; use Ada.Text_IO;
with Ada.Real_Time; use Ada.Real_Time;
with Free;
procedure Probe is
   File : File_Type;
   Xs : array (0..4095) of Integer;
   Start : Time;
   Sum : Integer;
   Ns : Long_Long_Integer;
begin
   Open(File, In_File, "inputs.txt");
   for I in Xs'Range loop Xs(I) := Integer'Value(Get_Line(File)); end loop;
   Close(File);
   for R in 1..10 loop
      Sum := 0;
      Start := Clock;
      for I in Xs'Range loop
         if Free(Xs(I)) then Sum := Sum + 1 + I mod 127; end if;
      end loop;
      Ns := Long_Long_Integer(To_Duration(Clock - Start) * 1_000_000_000);
      Put_Line("B " & Ns'Image & " " & Sum'Image);
   end loop;
end Probe;
