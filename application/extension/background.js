async function openReview(tab) {
  const destination=new URL(chrome.runtime.getURL('review.html'))
  try {
    if (!Number.isInteger(tab.id) || new URL(tab.url).protocol!=='https:') throw new Error('Unsupported tab')
    const [source]=await chrome.scripting.executeScript({target:{tabId:tab.id},world:'ISOLATED',
      func:()=>document.location.protocol==='https:' && window.top===window.self})
    if (!source?.result || !source.documentId) throw new Error('No accessible source document')
    destination.hash=new URLSearchParams({tab:String(tab.id),document:source.documentId}).toString()
  } catch {
    destination.hash='unavailable'
  }
  await chrome.tabs.create({url:destination.href})
}

chrome.action.onClicked.addListener(openReview)
