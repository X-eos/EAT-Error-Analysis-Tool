// Sample: Correct program (no errors expected)
#include <stdio.h>

int main() {
    int count = 0;
    int total = 0;
    float average;
    char grade = 'A';

    /* add the numbers 1..10 */
    while (count < 10) {
        count = count + 1;
        total += count;
    }

    average = total / 10.0;

    if (average >= 5.0 && grade == 'A') {
        printf("Average: %f\n", average);
    } else {
        printf("Grade: %c\n", grade);
    }

    for (int i = 0; i < 3; i++) {
        printf("i = %d\n", i);
    }

    return 0;
}
