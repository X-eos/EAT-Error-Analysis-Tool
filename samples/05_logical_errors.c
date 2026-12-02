// Sample: Logical errors (warnings)
#include <stdio.h>

int main() {
    int temp;
    int a;
    int b;
    int x = 4;
    int y = 2;

    b = a + 1;
    x = y / 0;

    if (x = 5) {
        printf("x is five\n");
    }

    if (x > 100) {
        while (1) {
            printf("forever\n");
        }
    }

    int i = 0;
    while (i < 10) {
        printf("%d\n", i);
    }

    y == 3;
    printf("%d %d\n", x);
    return 0;
    b = 1;
}
