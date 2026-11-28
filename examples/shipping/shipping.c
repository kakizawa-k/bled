_Static_assert((unsigned)-1 == 4294967295u, "requires a 32-bit unsigned int");

#ifdef _WIN32
__declspec(dllexport)
#endif
unsigned discounted_shipping_fee(unsigned subtotal, unsigned discount) {
    unsigned net = subtotal >= discount ? subtotal - discount : 0;
    return net >= 5000 ? 0 : 600;
}
