#[allow(dead_code)]
mod shipping;

use std::env;
use std::ffi::OsStr;
use std::process::{Command, ExitCode};

// The bridge transports two integer arguments and one reply. The generated
// module owns the shipping rule. Isolated CPython needs only its standard library.
const CALL_FEE: &str = r#"
import runpy, sys
fee = runpy.run_path(sys.argv[1])["discounted_shipping_fee"]
print(fee(int(sys.argv[2]), int(sys.argv[3])))
"#;

fn python_fee(
    executable: &OsStr,
    module: &OsStr,
    subtotal: u32,
    discount: u32,
) -> Result<u32, &'static str> {
    let child = Command::new(executable)
        .args(["-I", "-S", "-B", "-c", CALL_FEE])
        .arg(module)
        .args([subtotal.to_string(), discount.to_string()])
        .output()
        .map_err(|_| "shipping_python_start_failed")?;
    if !child.status.success() {
        return Err("shipping_python_call_failed");
    }
    let reply = std::str::from_utf8(&child.stdout)
        .ok()
        .and_then(|s| s.trim_end().parse().ok());
    reply.ok_or("shipping_python_invalid_reply")
}

fn amount(arg: &OsStr) -> Result<u32, &'static str> {
    arg.to_str()
        .and_then(|s| s.parse().ok())
        .ok_or("invalid_order_amount")
}

fn order() -> Result<(), &'static str> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let (subtotal, discount, fee) = match args.as_slice() {
        [mode, a, d] if mode == "native" => {
            let (a, d) = (amount(a)?, amount(d)?);
            (a, d, shipping::discounted_shipping_fee(a, d))
        }
        [mode, a, d, executable, module] if mode == "python" => {
            let (a, d) = (amount(a)?, amount(d)?);
            (a, d, python_fee(executable, module, a, d)?)
        }
        _ => return Err("usage: order native SUBTOTAL DISCOUNT | order python SUBTOTAL DISCOUNT PYTHON GENERATED_MODULE"),
    };
    let total = u64::from(subtotal.saturating_sub(discount)) + u64::from(fee);
    println!("fee_yen={fee} total_yen={total}");
    Ok(())
}

fn main() -> ExitCode {
    match order() {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("{message}");
            ExitCode::FAILURE
        }
    }
}
