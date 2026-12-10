export type Role = "user" | "assistant";

export interface Task {
  id: string;
  title: string;
  dependsOn: string[];
  doneWhen?: string;
}

export interface Plan {
  goal: string;
  analysis?: string;
  questions: string[];
  tasks: Task[];
}

export interface Message {
  id: string;
  role: Role;
  text: string;
  plan?: Plan;
  /** true when the reply came from the built-in demo instead of the backend */
  demo?: boolean;
  error?: string;
  createdAt: number;
}

export interface Chat {
  id: string;
  title: string;
  messages: Message[];
  updatedAt: number;
}

export interface User {
  name: string;
  email: string;
}

export type SkillLevel = "beginner" | "intermediate" | "advanced";

export interface Settings {
  serverUrl: string;
  apiKey: string;
  skillLevel: SkillLevel;
  demoMode: boolean;
}
