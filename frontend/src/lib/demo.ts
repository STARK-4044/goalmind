import type { Plan, Task } from "./types";

/** Offline stand-in for the model so the UI can be tried without the backend. */
export function demoPlan(goal: string): Plan {
  const g = goal.toLowerCase();
  const software = /(app|website|site|web|api|bot|dashboard|platform|tool|software)/.test(g);
  const learning = /(learn|study|course|exam|master|understand)/.test(g);
  const ship = /(deploy|launch|publish|release|live|ship)/.test(g);
  const hasDeadline = /(in \d+|by |week|month|day|deadline)/.test(g);

  const steps: [string, number[], string][] = learning
    ? [
        ["Gather a course and practice source", [], "One main resource and one exercise site are chosen."],
        ["Learn the fundamentals", [1], "You can explain the core ideas without notes."],
        ["Practise with small exercises", [2], "You solve 10 exercises without help."],
        ["Study the advanced topics", [3], "Each advanced topic has one worked example."],
        ["Build a small project", [4], "A working project uses most of what you learned."],
      ]
    : software
      ? [
          ["Define features and users", [], "Core features and who uses them are written down."],
          ["Design the data model", [1], "Every field the features need is listed with its type."],
          ["Set up the project", [1], "The empty project builds and runs locally."],
          ["Build the core features", [2, 3], "Each core feature works end to end with saved data."],
          ["Test the main workflows", [4], "Every feature passes manual checks with no errors."],
        ]
      : [
          ["Define what success looks like", [], "One measurable outcome and a target date are written down."],
          ["Research options and constraints", [1], "Budget, time and 3 options are compared."],
          ["Make a step-by-step schedule", [2], "Each week has one clear milestone."],
          ["Do the first milestone", [3], "The first milestone is complete and reviewed."],
          ["Review progress and adjust", [4], "The plan is updated after the first review."],
        ];
  if (ship) steps.push([software ? "Deploy it" : "Launch it", [steps.length], "It is live and the first users can use it."]);

  const tasks: Task[] = steps.map(([title, deps, doneWhen], i) => ({
    id: `t${i + 1}`,
    title,
    dependsOn: deps.map((d) => `t${d}`),
    doneWhen,
  }));

  return {
    goal,
    analysis: learning
      ? "Learning goal: build understanding first, then practise, then apply it in a project."
      : software
        ? "Software goal: agree features and data first; build and test before releasing."
        : "General goal: define success clearly, then work in short milestones.",
    questions: hasDeadline ? [] : ["Do you have a deadline in mind?"],
    tasks,
  };
}
