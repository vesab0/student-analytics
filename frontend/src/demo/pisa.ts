import json from './data/pisa.json'

import type { FocusKey } from '../api/types'

interface PisaQuestion {
  code: string
  options: string[]
  codes: number[]
  world: number[]
  kosovo: number[]
  answered: number
}

export const pisa = json as unknown as {
  students: number
  countries: number
  kosovoStudents: number
  maths: { world: { mean: number; below: number }; kosovo: { mean: number; below: number }; replay: number }
  template: string[]
  questions: PisaQuestion[]
  model: { slope: number; intercept: number; weights: Record<string, { blank: number; options: number[] }> }
  profiles: { mean: number[]; sd: number[]; centers: number[][]; world: number[] }
  replay: (number | null)[][]
  quality: { noMaths: number; noSchool: number; noAnswers: number; blank: number; answers: number }
}

export interface Meta {
  topic: string
  text: string
  measure: string
  codes: number[]
  bad: 'high' | 'low' | null
}

const weeks = 'In the last two full weeks of school, how often did this happen?'
const agree = 'How much do you agree?'
const year = 'In the past 12 months, how often did this happen at school?'
const lessons = 'How often does this happen in your science lessons?'
const ai = 'How often do you use AI chatbots (such as ChatGPT) for your school work to do this?'

export const META: Record<string, Meta> = {
  ST062Q01TA: { topic: 'Attendance', text: `${weeks} I skipped a whole school day.`, measure: 'Skipped at least one whole day', codes: [2, 3, 4], bad: 'high' },
  ST062Q02TA: { topic: 'Attendance', text: `${weeks} I skipped some classes.`, measure: 'Skipped at least one class', codes: [2, 3, 4], bad: 'high' },
  ST062Q03TA: { topic: 'Attendance', text: `${weeks} I arrived late for school.`, measure: 'Arrived late at least once', codes: [2, 3, 4], bad: 'high' },
  ST034Q01TA: { topic: 'Belonging', text: `${agree} I feel like an outsider (or left out of things) at school.`, measure: 'Feel like an outsider', codes: [1, 2], bad: 'high' },
  ST034Q02TA: { topic: 'Belonging', text: `${agree} I make friends easily at school.`, measure: 'Make friends easily', codes: [1, 2], bad: 'low' },
  ST034Q03TA: { topic: 'Belonging', text: `${agree} I feel like I belong at school.`, measure: 'Feel they belong at school', codes: [1, 2], bad: 'low' },
  ST034Q06TA: { topic: 'Belonging', text: `${agree} I feel lonely at school.`, measure: 'Feel lonely at school', codes: [1, 2], bad: 'high' },
  ST038Q04NA: { topic: 'Bullying', text: `${year} Other students made fun of me.`, measure: 'Made fun of, at least monthly', codes: [3, 4], bad: 'high' },
  ST038Q05NA: { topic: 'Bullying', text: `${year} I was threatened by other students.`, measure: 'Threatened, at least monthly', codes: [3, 4], bad: 'high' },
  ST038Q07NA: { topic: 'Bullying', text: `${year} I got hit or pushed around by other students.`, measure: 'Hit or pushed, at least monthly', codes: [3, 4], bad: 'high' },
  ST038Q08NA: { topic: 'Bullying', text: `${year} Other students spread nasty rumours about me.`, measure: 'Nasty rumours, at least monthly', codes: [3, 4], bad: 'high' },
  ST265Q03JA: { topic: 'Safety', text: `${agree} I feel safe in my classrooms at school.`, measure: 'Feel safe in the classroom', codes: [1, 2], bad: 'low' },
  ST265Q04JA: { topic: 'Safety', text: `${agree} I feel safe at other places at school (such as the hallway, cafeteria or restroom).`, measure: 'Feel safe elsewhere at school', codes: [1, 2], bad: 'low' },
  ST097Q02TA: { topic: 'Lessons', text: `${lessons} There is noise and disorder.`, measure: 'Noise and disorder in most science lessons', codes: [1, 2], bad: 'high' },
  ST097Q06DA: { topic: 'Lessons', text: `${lessons} Students get distracted by using digital resources (such as smartphones, websites or apps).`, measure: 'Digital distraction in most science lessons', codes: [1, 2], bad: 'high' },
  ST100Q01TA: { topic: 'Lessons', text: `${lessons} The teacher shows an interest in every student’s learning.`, measure: 'Science teacher shows interest in most lessons', codes: [1, 2], bad: 'low' },
  ST296Q04JA: { topic: 'Homework', text: 'In a typical school week, how much time do you spend on homework in all subjects?', measure: 'More than 2 hours of homework a day', codes: [4, 5, 6], bad: null },
  ST438Q01DA: { topic: 'AI use', text: `${ai} To summarize a text I had to read.`, measure: 'Use AI to summarise texts, at least weekly', codes: [4, 5], bad: null },
  ST438Q03DA: { topic: 'AI use', text: `${ai} To draft texts for writing assignments.`, measure: 'Use AI to draft texts, at least weekly', codes: [4, 5], bad: null },
  ST438Q04DA: { topic: 'AI use', text: `${ai} To help me learn.`, measure: 'Use AI to help them learn, at least weekly', codes: [4, 5], bad: null },
  ST322Q01JA: { topic: 'Phones', text: 'How often do you do this? I turn off notifications from social networks and apps on my digital devices during class.', measure: 'Turn off notifications in class most of the time', codes: [4, 5], bad: 'low' },
  ST322Q07JA: { topic: 'Phones', text: 'How often do you feel this way? I feel nervous or anxious when I don’t have my digital device near me.', measure: 'Anxious without their device most of the time', codes: [4, 5], bad: 'high' },
  ST300Q01JA: { topic: 'Family and effort', text: 'How often do your parents or someone in your family discuss with you how well you are doing at school?', measure: 'Family discusses school, at least weekly', codes: [4, 5], bad: 'low' },
  ST307Q01JA: { topic: 'Family and effort', text: `${agree} I keep working on a task until it is finished.`, measure: 'Keep working until a task is finished', codes: [4, 5], bad: 'low' },
}

export const PROFILES = [
  ['Disconnected', 'Less likely to feel they belong or feel safe, more likely to feel lonely'],
  ['Settled, often uses AI', 'Rarely skips, feels they belong, uses AI chatbots a lot'],
  ['Settled, rarely uses AI', 'Rarely skips, feels they belong, hardly uses AI chatbots'],
  ['Often absent', 'Skips classes or whole days much more often than others'],
] as const

export const FOCUS: Record<FocusKey, { title: string; main: string; questions: string[]; ask: string; options: string[] }> = {
  skipping: {
    title: 'Skipping', main: 'ST062Q02TA', questions: ['ST062Q01TA', 'ST062Q02TA'],
    ask: 'Many of us skipped classes lately. What would help you most to come to every class?',
    options: ['Help to catch up, because I’m behind', 'Lessons that feel more useful or interesting', 'An easier way to get to school', 'Fewer problems with other students', 'Support with something at home', 'Something else', 'I don’t skip classes'],
  },
  lateness: {
    title: 'Arriving late', main: 'ST062Q03TA', questions: ['ST062Q03TA'],
    ask: 'Many of us arrived late recently. What would help you most to be on time?',
    options: ['Better transport to school', 'More time between lessons', 'Help with my sleep or morning routine', 'Support with something at home', 'Something else', 'I’m not late'],
  },
  phones: {
    title: 'Phones in class', main: 'ST322Q01JA', questions: ['ST322Q01JA'],
    ask: 'Phones interrupt many of our lessons. What would help you most to leave yours alone in class?',
    options: ['One clear rule that everyone follows', 'A place to put phones during lessons', 'Lessons with more for us to do', 'A way for my family to reach me if needed', 'Something else', 'My phone doesn’t distract me'],
  },
}

export const HELP_TOPICS = ['Studying or catching up', 'Attendance', 'Problems with other students', 'Something at home', 'Something else']
