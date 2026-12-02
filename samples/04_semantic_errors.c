// Sample: Semantic errors
#include <stdio.h>

int main() {
    int a;
    int a;
    sum = 10;
    int b = "text";
    int while = 3;
    float f = 2.5;
    int r = 7 % f;
    char c = "x";
    a = 1;
    b = a;
    printf("%d %d %d %c\n", a, b, r, c);
    break;
    return 0;
}
