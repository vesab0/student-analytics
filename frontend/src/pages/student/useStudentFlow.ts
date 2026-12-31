import { useState } from 'react'
import { uuid } from '../../api/mode'

const INTRO = -1

export function useStudentFlow<A>(empty: A) {
  const [id, setId] = useState(uuid)
  const [answers, setAnswers] = useState(empty)
  const [step, setStep] = useState(INTRO)
  const [sent, setSent] = useState(false)
  const [failed, setFailed] = useState('')

  const go = (to: number) => {
    setStep(to)
    setFailed('')
    scrollTo(0, 0)
  }
  const send = (submit: Promise<void>) =>
    void submit.then(() => { setSent(true); scrollTo(0, 0) }, (e: Error) => setFailed(e.message))
  const restart = () => {
    setId(uuid())
    setAnswers(empty)
    setSent(false)
    go(INTRO)
  }

  return { id, answers, setAnswers, step, intro: step === INTRO, sent, failed, fail: setFailed, go, send, restart }
}
