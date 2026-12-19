import { createContext, useContext } from 'react'

export const ViewContext = createContext<{ viewing: boolean; view: (teacherId: number) => void; stop: () => void }>({
  viewing: false, view: () => {}, stop: () => {},
})
export const useView = () => useContext(ViewContext)
export const useReadOnly = () => useView().viewing
