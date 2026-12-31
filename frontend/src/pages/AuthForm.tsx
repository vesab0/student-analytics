import type { ReactNode } from 'react'
import { Form } from '../components/ui'

export default function AuthForm({ title, submitLabel, onSubmit, disabled, footer, children }: {
  title: string; submitLabel: string; onSubmit: () => Promise<unknown>; disabled?: boolean; footer: ReactNode; children: ReactNode
}) {
  return (
    <>
      <Form className="auth" submitLabel={submitLabel} onSubmit={onSubmit} disabled={disabled}>
        <h1>{title}</h1>
        {children}
      </Form>
      <p className="auth-footer">{footer}</p>
    </>
  )
}
