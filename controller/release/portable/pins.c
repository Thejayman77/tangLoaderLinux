// Host check. Use the same slot, image and path predicates as the staged S3.
#include "linux_slot.h"
#include "linux_setup.h"
#include "lease.h"

int main(void)
{
    core_header_t h;
    if (fread(&h, sizeof h, 1, stdin) != 1 || !linux_slot(1, &h)) return 1;
    const char *paths[] = {TL_NORMAL, TL_CHECK, TL_INSTALL};
    bool (*pins[])(const check_image *) = {pin_TLRW, check_expected, pin_INSTALL};
    for (int i = 0; i < 3; ++i) {
        check_image proof;
        if (fread(&proof, sizeof proof, 1, stdin) != 1 || !pins[i](&proof)) return 2;
        puts(paths[i]);
    }
    return getchar() != EOF;
}
