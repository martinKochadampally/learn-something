Teaching a computer science topic well is about helping students understand **how something works, why it works, and when to use it**, rather than simply memorizing syntax or definitions.

A great CS lesson takes students from intuition to independent problem-solving.

## **1. Follow a clear teaching framework**

1

**Motivate**

Introduce a real problem that the concept solves.

2

**Build intuition**

Use an analogy, visualization, or everyday example.

3

**Explain the concept**

Introduce the formal definition and underlying logic.

4

**Demonstrate**

Work through an example step by step.

5

**Practice together**

Let students predict, explain, and contribute.

6

**Independent application**

Give students a new problem to solve themselves.

7

**Reflect**

Discuss limitations, misconceptions, and alternative approaches.

## **2. Example: Teaching binary search**

Rather than starting with code, start with a question:

*"I'm thinking of a number between 1 and 100. How can you guess it in as few attempts as possible?"*

Let students develop their own strategy before introducing binary search.

### **Visualizing binary search**

Find the target number 70 in a sorted array.

Step 1: Check the middle

10

20

30

40

50

60

70

80

Step 2: Eliminate the left half

~~10~~

~~20~~

~~30~~

~~40~~

50

60

70

80

Step 3: Check the remaining half

~~10~~

~~20~~

~~30~~

~~40~~

~~50~~

~~60~~

70

80

&#x20;Target found in 3 comparisons.

Once students understand the idea, introduce the implementation:

```
def binary_search(arr, target):    low, high = 0, len(arr) - 1    while low <= high:        mid = (low + high) // 2        if arr[mid] == target:            return mid        elif arr[mid] < target:            low = mid + 1        else:            high = mid - 1    return -1
```

Then ask questions that test understanding:

- Why does the array need to be sorted?
- What happens if the target doesn't exist?
- Why is binary search \\(O(\log n)\\)?
- What would happen if we changed `mid + 1` to `mid`?

Now students are reasoning about the algorithm rather than just copying it.

## **3. Structure your lesson effectively**

Here is an example structure for a 60-minute CS lesson.

### **Lesson breakdown**

60 minutes

Hook and motivation

5 min

Conceptual explanation

10 min

Live demonstration

10 min

Guided practice

15 min

Independent problem-solving

15 min

Recap and assessment

5 min

## **4. Techniques that make CS teaching better**

| Technique              | How to apply it                                                                |
| ---------------------- | ------------------------------------------------------------------------------ |
| Live coding            | Write code in front of students instead of presenting only finished solutions. |
| Visualization          | Show how variables, memory, data structures and algorithms change.             |
| Prediction             | Ask students what code will output before running it.                          |
| Scaffolding            | Start with simple examples and gradually increase complexity.                  |
| Debugging              | Intentionally introduce mistakes and solve them together.                      |
| Socratic questioning   | Ask why something works instead of immediately giving the answer.              |
| Active recall          | Ask students to explain concepts without looking at notes.                     |
| Real-world application | Connect abstract concepts to actual software systems.                          |

## **5. Avoid common teaching mistakes**

- Introducing syntax before explaining the underlying idea.
- Assuming students already understand prerequisite concepts.
- Spending the entire lesson lecturing.
- Using unnecessarily complicated examples.
- Hiding mistakes during live coding.
- Moving on just because nobody asks questions.
- Assessing memorization instead of understanding.

## **6. How to know whether you've taught a topic well**

By the end of a lesson, students should be able to:

- **Explain** the concept in their own words.
- **Trace** an example manually.
- **Implement** it without copying.
- **Debug** an incorrect implementation.
- **Apply** it to an unfamiliar problem.
- **Evaluate** when to use it and when not to.

My favorite general principle for teaching computer science is:

**Why → What → How → Practice → What if?**

Teach the problem before the solution, the intuition before the implementation, and the reasoning before the optimization. The goal isn't to make students dependent on your explanations — it's to teach them how to think independently.