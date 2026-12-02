// Sample: Syntax errors
#include <stdio.h>

int main() {
    int a = 5
    int b = 10;
    if (a > 5 {
        b = 1;
    }
    if () {
        b = 2;
    }
    a = 5 + ;
    while (b < 20 {
        b = b + 1;
    }
    printf("%d %d\n", a, b);
    return 0;
}
