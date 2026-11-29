#![cfg_attr(target_arch = "wasm32", no_std)]

/// Shipping fee in yen for an order subtotal in yen.
#[no_mangle]
pub extern "C" fn shipping_fee(subtotal: u32) -> u32 {
    if subtotal >= 5_000 { 0 } else { 600 }
}

#[cfg(not(target_arch = "wasm32"))]
fn main() {
    for subtotal in std::env::args().skip(1) {
        println!("{}", shipping_fee(subtotal.parse().expect("expected a u32 subtotal")));
    }
}

#[cfg(target_arch = "wasm32")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    core::arch::wasm32::unreachable()
}
