import { useEffect, useState, type ReactNode } from 'react'
import { DEMO } from '../api/mode'
import { useAuth } from '../auth/AuthContext'
import { CompareLegend, CompareList } from '../components/CompareList'
import { PageHead, Source, Tag } from '../components/ui'
import { FOCUS, META } from '../demo/pisa'
import { PENCIL, TRASH } from '../components/icons'

export default function Guide() {
  return useAuth().user!.role === 'admin' ? <AdminGuide /> : <TeacherGuide />
}

const ACTIONS: [topic: string, actions: string[]][] = [
  ['Skipping and lateness', [
    'Notice absences the same week and talk to the student privately. Ask what got in the way before mentioning consequences.',
    'Contact families early, and also when things get better.',
    'Give students who missed lessons a clear way to catch up. Being behind is a reason to stay away again.',
    'If transport or the timetable is the problem, take it to the school leadership. A class rule won’t fix a late bus.',
  ]],
  ['Belonging and loneliness', [
    'Greet students by name and speak to each one about something during the week.',
    'Choose the groups and seats yourself, and change them regularly, so nobody is always left over.',
    'Give quieter students a clear role in group work.',
  ]],
  ['Bullying and safety', [
    'Don’t wait for a second check-in. Follow the school’s procedure and involve the counsellor or leadership.',
    'Watch the places adults usually don’t: corridors, toilets, the yard and class group chats.',
    'Never try to work out who gave an answer.',
  ]],
  ['Phones and distraction', [
    'Agree on one rule with the class, say why, and apply it the same way every time.',
    'Decide where phones go during lessons, and how families can reach students in an emergency.',
    'Plan lessons so there is no long stretch with nothing to do.',
  ]],
  ['Noise and disorder', [
    'Teach two or three routines, for example how a lesson starts, and practise them until they are habits.',
    'Say what you want to see, and notice it when it happens.',
  ]],
  ['Not finishing tasks', [
    'Split big tasks into steps that can be finished in one lesson.',
    'Give short feedback while students work, so being stuck doesn’t turn into giving up.',
  ]],
  ['Homework and AI use', [
    'Set less homework with a clearer purpose, and look at it afterwards.',
    'Say which uses of AI help learning (explaining, quizzing) and which replace it (writing the answer). Show both.',
  ]],
  ['Family', [
    'Send families one easy question they can ask at home, such as “What did you work on this week?”',
  ]],
]

const TEACHER_NAV = ['Check-ins', 'Classes', 'Action plans', 'Help requests']
const ADMIN_NAV = ['Users', 'Question bank', 'PISA import']

// The pictures are built from the app's own styles. They are inert, so nothing in them can be pressed.
function Click({ children }: { children: ReactNode }) {
  return <span className="click">{children}</span>
}

function Button({ children, primary }: { children: ReactNode; primary?: boolean }) {
  return <button type="button" className={primary ? 'primary' : undefined}>{children}</button>
}

function Screen({ nav, on, pick, children }: { nav: string[]; on: string; pick?: boolean; children: ReactNode }) {
  return (
    <div className="screen" inert>
      <div className="screen-nav">
        {nav.map((item) => <span key={item} className={item === on ? 'on' : undefined}>{item === on && pick ? <Click>{item}</Click> : item}</span>)}
      </div>
      <div className="screen-body">{children}</div>
    </div>
  )
}

interface Slide { part: string; title: string; text?: string; body: ReactNode }

function Deck({ slides }: { slides: Slide[] }) {
  const [at, setAt] = useState(0)
  const last = slides.length - 1
  useEffect(() => {
    const press = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight') setAt((i) => Math.min(last, i + 1))
      if (e.key === 'ArrowLeft') setAt((i) => Math.max(0, i - 1))
    }
    addEventListener('keydown', press)
    return () => removeEventListener('keydown', press)
  }, [last])
  const slide = slides[at]
  const parts = [...new Set(slides.map((s) => s.part))]
  return (
    <section className="card deck" aria-roledescription="slideshow">
      <div className="row">
        {parts.map((part) => (
          <button key={part} className={part === slide.part ? 'primary' : undefined} onClick={() => setAt(slides.findIndex((s) => s.part === part))}>{part}</button>
        ))}
      </div>
      <div key={at} className="slide" aria-live="polite">
        <h2>{slide.title}</h2>
        {slide.text && <p className="muted">{slide.text}</p>}
        {slide.body}
      </div>
      <div className="deck-nav">
        <button disabled={at === 0} onClick={() => setAt(at - 1)}>← Back</button>
        <span className="muted small">{at + 1} of {slides.length}</span>
        <button className="primary" onClick={() => setAt(at === last ? 0 : at + 1)}>{at === last ? 'Start over' : 'Next →'}</button>
      </div>
    </section>
  )
}

function Choices({ name, options, chosen }: { name: string; options: string[]; chosen: number }) {
  return options.map((o, i) => <label key={o} className="check"><input type="radio" name={name} defaultChecked={i === chosen} />{o}</label>)
}

function studentSlides(): Slide[] {
  const skipped = META.ST062Q02TA
  const phones = FOCUS.phones
  return [
    {
      part: 'What students see', title: 'They open your link', text: 'On their own phone. No account, no name.',
      body: (
        <div className="phone" inert>
          <strong>January check-in</strong>
          <p className="small">12 questions, about 2 minutes. We don’t ask for your name. Skip any question you don’t want to answer.</p>
          <div className="box"><strong>1. {skipped.text}</strong><Choices name="guide-survey" options={['Never', 'One or two times', 'Three or four times', 'Five or more times']} chosen={1} /></div>
          <Button primary>Send 12 of 12 answers</Button>
        </div>
      ),
    },
    {
      part: 'What students see', title: 'After sending',
      body: (
        <div className="phone" inert>
          <strong>Thank you, your answers were sent</strong>
          <p className="small">They see how many 15-year-olds around the world answered the same.</p>
          <div className="box">
            <strong>Would you like to talk to someone?</strong>
            <p className="small">Your teacher sees your name and what you write here, but not your survey answers.</p>
            <Button>Ask for a talk</Button>
          </div>
        </div>
      ),
    },
    {
      part: 'What students see', title: 'Your follow-up questions, if you send them', text: 'They write anything, or tap a suggestion. You read it without names, after 5 answers.',
      body: (
        <div className="phone" inert>
          <p className="small muted">Question 1 of 2</p>
          <div className="box">
            <strong>{phones.ask}</strong>
            <textarea readOnly value={phones.suggestions[0]} />
            <div className="row">{phones.suggestions.slice(0, 3).map((s) => <button key={s} type="button" className="chip">{s}</button>)}</div>
          </div>
          <div className="row"><Button>Previous</Button><Button primary>Next</Button></div>
        </div>
      ),
    },
  ]
}

const EXAMPLE = [{
  code: 'example', topic: 'Attendance', measure: 'Skipped at least one class', answered: 24,
  share: 58, low: 39, high: 75, world: 28, kosovo: 36, previous: null, verdict: 'worse' as const,
  options: [],
}]

function Topics() {
  const [at, setAt] = useState(0)
  return (
    <>
      <div className="row">
        {ACTIONS.map(([topic], i) => <button key={topic} aria-pressed={i === at} onClick={() => setAt(i)}>{topic}</button>)}
      </div>
      <ul>{ACTIONS[at][1].map((a) => <li key={a}>{a}</li>)}</ul>
    </>
  )
}

const teacherSlides = (): Slide[] => [
  {
    part: 'Where to click', title: '1. Add your class', text: 'Once per class. Enter its name and how many students it has.',
    body: (
      <Screen nav={TEACHER_NAV} on="Classes" pick>
        <div className="bar-row"><strong>Classes</strong><Click><Button primary>Add class</Button></Click></div>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '2. Start a check-in', text: 'Go to Check-ins and press the blue button.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins" pick>
        <div className="bar-row"><strong>Check-ins</strong><Click><Button primary>New check-in</Button></Click></div>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '3. Save it', text: 'Give it a title and pick the class. The questions are already chosen.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins">
        <strong>New check-in</strong>
        <div className="row"><input readOnly value="January check-in" size={16} /><input readOnly value="10-A" size={5} /></div>
        <label className="check"><input type="checkbox" defaultChecked />12 ready-made questions</label>
        <div><Click><Button primary>Save as draft</Button></Click></div>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '4. Open it', text: 'Do this when the class is ready. Questions can’t change afterwards.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins">
        <div className="bar-row"><strong>10-A, January check-in</strong><Tag kind="draft" /></div>
        <div className="row"><Button>{PENCIL}</Button><Click><Button primary>Open for answers</Button></Click><Button><span className="red">{TRASH}</span></Button></div>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '5. Share, then close', text: 'Send the link or show the QR code. Press Close when they have answered.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins">
        <div className="bar-row"><strong>Share this link with your class</strong><Click><Button>Close</Button></Click></div>
        <div className="row"><input readOnly value="…/s/x7Kq2m" size={16} /><Click><Button>Copy link</Button></Click></div>
        <p className="small muted">▸ Show a QR code for phones</p>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '6. Read the results', text: 'They appear on the same page after 5 answers. Start with what is worse than the world.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins">
        <div className="bar-row"><strong>1 thing to look at</strong><Source kind="sample" /></div>
        <CompareLegend />
        <CompareList results={EXAMPLE} previousTitle={null} />
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '7. Ask why', text: 'Open “Ask the class”. Press a question to change it, delete it or write your own, then send. One QR code covers them all.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins">
        <strong>Ask the class what would help</strong>
        <p className="small">▸ {FOCUS.skipping.ask}</p>
        <p className="small">▸ {FOCUS.phones.ask}</p>
        <div><Click><Button primary>Send 2 questions</Button></Click></div>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '8. Write down what you will do', text: 'One or two actions with a date. Run another check-in later to see if it changed.',
    body: (
      <Screen nav={TEACHER_NAV} on="Check-ins">
        <div className="bar-row"><strong>Action plans</strong><Click><Button>Add an action plan</Button></Click></div>
        <p className="small">Call the families of students who miss class. <span className="muted">Goal: 40%</span></p>
      </Screen>
    ),
  },
  ...studentSlides(),
  {
    part: 'Making it count', title: 'One round, about 8 weeks', text: 'The app does not raise results by itself. What you do after the check-in might.',
    body: (
      <ol className="timeline">
        <li><strong>Week 1</strong>Run a check-in</li>
        <li><strong>Same week</strong>Show the class what you saw and ask what would help</li>
        <li><strong>Weeks 2 to 7</strong>Do one or two changes, every time</li>
        <li><strong>Week 8</strong>Check in again, keep what worked</li>
      </ol>
    ),
  },
  {
    part: 'Making it count', title: 'What you can try', text: 'Press a topic. These are ideas, not guarantees.',
    body: <Topics />,
  },
  {
    part: 'Making it count', title: 'Keep in mind',
    body: (
      <ul>
        <li><strong>If a student may be in danger, act now</strong> and follow your school’s child protection procedure.</li>
        <li><strong>Answer help requests quickly and in private.</strong></li>
        <li><strong>Never punish a class for its answers</strong> or guess who wrote what.</li>
        <li><strong>Small changes can be chance.</strong> In a class of 25, one student is 4 percentage points.</li>
        <li><strong>The maths estimate is rough.</strong> Never use it to grade or group students.</li>
        <li><strong>Check your own evidence too:</strong> attendance, finished work, test scores.</li>
      </ul>
    ),
  },
]

function TeacherGuide() {
  return (
    <div className="guide">
      <PageHead title="Guide">Press Next, or use the arrow keys. The orange circle shows where to click.</PageHead>
      <Deck slides={teacherSlides()} />
    </div>
  )
}

const adminSlides = (): Slide[] => [
  {
    part: 'Where to click', title: '1. Check the PISA import', text: 'It is started from the command line (backend/data/README.md). Without it, teachers see no results.',
    body: (
      <Screen nav={ADMIN_NAV} on="PISA import" pick>
        <div className="bar-row"><strong>PISA import</strong><Source kind="pisa" /></div>
        <p className="small muted">Check the rows read, saved and rejected.</p>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '2. Review the questions', text: 'Only make wording clearer, and not while a check-in is open. Keep at least 10 ready-made questions on.',
    body: (
      <Screen nav={ADMIN_NAV} on="Question bank" pick>
        <p className="small">I feel like I belong at school.</p>
        <div className="row"><Click><Button>{PENCIL}</Button></Click><Click><Button>Switch off</Button></Click></div>
      </Screen>
    ),
  },
  {
    part: 'Where to click', title: '3. Manage accounts', text: 'Invite people by email. Deactivate people who leave, and keep admins few.',
    body: (
      <>
        <Screen nav={ADMIN_NAV} on="Users" pick>
          <div className="row">
            <span className="small">teacher@school.example</span>
            <Click><select defaultValue="teacher"><option>teacher</option></select></Click>
            <Click><select defaultValue="Active"><option>Active</option></select></Click>
          </div>
        </Screen>
        {DEMO && <p className="small muted">In this demo only, press a teacher’s email under Users to see their account.</p>}
      </>
    ),
  },
  ...studentSlides(),
  {
    part: 'Making it count', title: 'One round, about 8 weeks', text: 'The app does not raise results by itself. Teachers need your support to act on it.',
    body: (
      <ol className="timeline">
        <li><strong>Before</strong>Name who handles bullying, safety and help requests</li>
        <li><strong>Week 1</strong>Give class time for the check-in</li>
        <li><strong>Week 2</strong>Meet teachers and hear what they need</li>
        <li><strong>Week 8</strong>Check again, with attendance and test records</li>
      </ol>
    ),
  },
  {
    part: 'Making it count', title: 'What only the school can fix',
    body: (
      <ul>
        <li>Late buses and timetables.</li>
        <li>Unsafe corridors and toilets.</li>
        <li>A phone rule that differs from room to room.</li>
        <li>No one to send a struggling student to.</li>
      </ul>
    ),
  },
  {
    part: 'Making it count', title: 'Keep in mind',
    body: (
      <ul>
        <li><strong>Don’t rank or evaluate teachers by these numbers.</strong> They will stop asking.</li>
        <li><strong>Small changes can be chance.</strong></li>
        <li><strong>Never try to identify students.</strong></li>
        <li><strong>Tell families</strong> what is asked and why, and follow your school’s rules on consent and data.</li>
      </ul>
    ),
  },
]

function AdminGuide() {
  return (
    <div className="guide">
      <PageHead title="Guide">Press Next, or use the arrow keys. The orange circle shows where to click.</PageHead>
      <Deck slides={adminSlides()} />
    </div>
  )
}
