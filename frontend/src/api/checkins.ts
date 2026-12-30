import * as fake from '../demo/fakeCheckins'
import { DEMO } from './mode'
import * as server from './serverCheckins'

export { isReplaying, pauseConsumer, sendBad, startReplay, stopReplay, templateQuestions } from '../demo/fakeCheckins'

export const listQuestions: typeof server.listQuestions = DEMO ? fake.listQuestions : server.listQuestions
export const listClasses: typeof server.listClasses = DEMO ? fake.listClasses : server.listClasses
export const saveClass: typeof server.saveClass = DEMO ? fake.saveClass : server.saveClass
export const deleteClass: typeof server.deleteClass = DEMO ? fake.deleteClass : server.deleteClass
export const listCheckins: typeof server.listCheckins = DEMO ? fake.listCheckins : server.listCheckins
export const getCheckin: typeof server.getCheckin = DEMO ? fake.getCheckin : server.getCheckin
export const saveCheckin: typeof server.saveCheckin = DEMO ? fake.saveCheckin : server.saveCheckin
export const setCheckinStatus: typeof server.setCheckinStatus = DEMO ? fake.setCheckinStatus : server.setCheckinStatus
export const deleteCheckin: typeof server.deleteCheckin = DEMO ? fake.deleteCheckin : server.deleteCheckin
export const listPlans: typeof server.listPlans = DEMO ? fake.listPlans : server.listPlans
export const savePlan: typeof server.savePlan = DEMO ? fake.savePlan : server.savePlan
export const setPlanStatus: typeof server.setPlanStatus = DEMO ? fake.setPlanStatus : server.setPlanStatus
export const setPlanNote: typeof server.setPlanNote = DEMO ? fake.setPlanNote : server.setPlanNote
export const deletePlan: typeof server.deletePlan = DEMO ? fake.deletePlan : server.deletePlan
export const listHelp: typeof server.listHelp = DEMO ? fake.listHelp : server.listHelp
export const setHelpStatus: typeof server.setHelpStatus = DEMO ? fake.setHelpStatus : server.setHelpStatus
export const setHelpNote: typeof server.setHelpNote = DEMO ? fake.setHelpNote : server.setHelpNote
export const deleteHelp: typeof server.deleteHelp = DEMO ? fake.deleteHelp : server.deleteHelp
export const getSurvey: typeof server.getSurvey = DEMO ? fake.getSurvey : server.getSurvey
export const submitAnswers: typeof server.submitAnswers = DEMO ? fake.submitAnswers : server.submitAnswers
export const requestHelp: typeof server.requestHelp = DEMO ? fake.requestHelp : server.requestHelp
export const getFollowUp: typeof server.getFollowUp = DEMO ? fake.getFollowUp : server.getFollowUp
export const answerFollowUp: typeof server.answerFollowUp = DEMO ? fake.answerFollowUp : server.answerFollowUp
export const listFollowUps: typeof server.listFollowUps = DEMO ? fake.listFollowUps : server.listFollowUps
export const askFollowUp: typeof server.askFollowUp = DEMO ? fake.askFollowUp : server.askFollowUp
export const updateFollowUp: typeof server.updateFollowUp = DEMO ? fake.updateFollowUp : server.updateFollowUp
export const closeFollowUp: typeof server.closeFollowUp = DEMO ? fake.closeFollowUp : server.closeFollowUp
export const deleteFollowUp: typeof server.deleteFollowUp = DEMO ? fake.deleteFollowUp : server.deleteFollowUp
export const addMadeUpFollowUpAnswers: typeof server.addMadeUpFollowUpAnswers = DEMO ? fake.addMadeUpFollowUpAnswers : server.addMadeUpFollowUpAnswers
export const whatIf: typeof server.whatIf = DEMO ? fake.whatIf : server.whatIf
