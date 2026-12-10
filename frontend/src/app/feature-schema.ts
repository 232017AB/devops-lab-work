export type Feature = {
  name: string;
  label: string;
  kind: 'number' | 'category';
  required: boolean;
  options?: string[];
  min?: number;
  max?: number;
  hint?: string;
};

export const FEATURES: Feature[] = [
  {
    name: 'Medu',
    label: "Mother's Education (0-4)",
    kind: 'number',
    required: true,
    min: 0,
    max: 4,
    hint: '0 = none, 4 = higher education',
  },
  {
    name: 'Fedu',
    label: "Father's Education (0-4)",
    kind: 'number',
    required: true,
    min: 0,
    max: 4,
    hint: '0 = none, 4 = higher education',
  },
  {
    name: 'reason',
    label: 'Reason for Choosing School',
    kind: 'category',
    required: true,
    options: ['course', 'home', 'reputation', 'other'],
  },
  {
    name: 'studytime',
    label: 'Weekly Study Time (1-4)',
    kind: 'number',
    required: true,
    min: 1,
    max: 4,
    hint: '1 = <2h, 2 = 2-5h, 3 = 5-10h, 4 = >10h',
  },
  {
    name: 'failures',
    label: 'Past Class Failures (0-3)',
    kind: 'number',
    required: true,
    min: 0,
    max: 3,
  },
  {
    name: 'Dalc',
    label: 'Workday Alcohol Consumption (1-5)',
    kind: 'number',
    required: true,
    min: 1,
    max: 5,
  },
  {
    name: 'Walc',
    label: 'Weekend Alcohol Consumption (1-5)',
    kind: 'number',
    required: true,
    min: 1,
    max: 5,
  },
  {
    name: 'absences',
    label: 'School Absences (0-75)',
    kind: 'number',
    required: true,
    min: 0,
    max: 75,
  },
  {
    name: 'G1',
    label: 'First Period Grade G1 (0-20)',
    kind: 'number',
    required: false,
    min: 0,
    max: 20,
    hint: 'Optional - leave blank at semester start (Stage 0)',
  },
  {
    name: 'G2',
    label: 'Second Period Grade G2 (0-20)',
    kind: 'number',
    required: false,
    min: 0,
    max: 20,
    hint: 'Optional - needs G1; blank = Stage 1 prediction',
  },
];

export const SAMPLE_STUDENT: Record<string, string | number> = {
  Medu: 4,
  Fedu: 4,
  reason: 'course',
  studytime: 2,
  failures: 0,
  Dalc: 1,
  Walc: 1,
  absences: 6,
  G1: 5,
  G2: 6,
};
