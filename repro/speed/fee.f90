@@SOURCE@@
program probe
  use iso_fortran_env, only: int64
  implicit none
  logical, external :: free_fee
  integer :: xs(4096), i, r, s
  integer(int64) :: start, finish, rate
  open(10,file="inputs.txt",status="old")
  do i=1,size(xs)
    read(10,*) xs(i)
  end do
  close(10)
  do r=1,10
    s=0
    call system_clock(start, rate)
    do i=1,size(xs)
      if(free_fee(xs(i))) s=s+1+mod(i-1,127)
    end do
    call system_clock(finish)
    print '(A,I0,1X,I0)', 'B ', (finish-start)*1000000000_int64/rate,s
  end do
end program
