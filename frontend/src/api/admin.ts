import * as fake from '../demo/fakeAdmin'
import { DEMO } from './mode'
import * as server from './serverAdmin'

export const listUsers: typeof server.listUsers = DEMO ? fake.listUsers : server.listUsers
export const updateUser: typeof server.updateUser = DEMO ? fake.updateUser : server.updateUser
export const listQuestions: typeof server.listQuestions = DEMO ? fake.listQuestions : server.listQuestions
export const updateQuestion: typeof server.updateQuestion = DEMO ? fake.updateQuestion : server.updateQuestion
export const listImportRuns: typeof server.listImportRuns = DEMO ? fake.listImportRuns : server.listImportRuns
// The demo has no backend to import into or send email from, so the pages hide these there.
export const { uploadImport, startTestImport, inviteUser } = server
