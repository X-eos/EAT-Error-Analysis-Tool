// Test 6: Student grade calculator with mixed mistakes
#include <stdio.h>

int main() {
    int marks = 78;
    int bonus;
    int students = 0;
    float average = 0.0;
    char grade;

    int total = marks + bonus;
    average = total / students;

    if (average >= 80) {
        grade = 'A';
    } else if (average >= 60) {
        grade = 'B'
    } else {
        grade = "C";
    }

    int passed = average > 40 ? 1 : 0;
    printf("Average: %f Grade: %c\n", average, grade);
    printf("Result: %d\n", result);
    return 0;
}
