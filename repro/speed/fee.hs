import GHC.Clock (getMonotonicTimeNSec)
import Control.Exception (evaluate)
import Data.List (foldl')
import Control.Monad (forM_)
@@SOURCE@@
main = do
  xs <- map read . lines <$> readFile "inputs.txt" :: IO [Int]
  evaluate (sum xs)
  forM_ [0..9 :: Int] $ \r -> do
    start <- getMonotonicTimeNSec
    -- Supply a runtime-dependent seed to prevent sharing a previously forced sum.
    total <- evaluate (foldl' (\a (i,x) -> if free x then a + 1 + mod i 127 else a) r (zip [0..] xs))
    stop <- getMonotonicTimeNSec
    putStrLn ("B " ++ show (stop-start) ++ " " ++ show (total-r))
