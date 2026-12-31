// The catalogue is a byte-for-byte snapshot of App OpenFabLab's mobile04/web/icons.js.
const marks = document.querySelectorAll('.workshop-mark')
if (marks.length) {
  import('./workshop-icons.js').then(({ activityIcon, icon }) => {
    for (const mark of marks) {
      const { workshop, hint, fallback } = mark.dataset
      const [symbol, tone = 'blue'] = activityIcon(workshop, hint, fallback)
      mark.dataset.symbol = symbol
      mark.dataset.tone = tone
      // Only local, constant paths from the catalogue. No user text in the SVG.
      mark.innerHTML = icon(symbol)
    }
  })
}
