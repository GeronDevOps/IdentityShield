import { createProtection } from './protection.js'

const operate = createProtection(chrome)
const popup = chrome.runtime.getURL('popup/index.html')

chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (sender.id !== chrome.runtime.id || sender.url !== popup) return false
  operate(message).then(respond)
  return true
})

chrome.runtime.onStartup.addListener(() => { void operate({ type: 'STATUS' }) })
chrome.runtime.onInstalled.addListener(() => { void operate({ type: 'STATUS' }) })
