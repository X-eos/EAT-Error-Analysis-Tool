// Test 8: Features outside the Mini C subset
#include <stdio.h>
#define SIZE 10

int main() {
    double price = 9.99;
    int values[SIZE];
    int *p;
    int len = strlen("abc");
    switch (len) {
    }
    printf("%f\n", price);
    return 0;
}
