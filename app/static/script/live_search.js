document.querySelectorAll('[data-live-search]').forEach(input => {
    let box = input.form.querySelector('.live_results')
    let timer

    input.addEventListener('input', () => {
        clearTimeout(timer)
        let q = input.value.trim()
        if (q.length < 2) {
            box.hidden = true
            return
        }
        timer = setTimeout(() => {
            box.textContent = 'Поиск...'
            box.hidden = false
            fetch(input.dataset.liveSearch + '?q=' + encodeURIComponent(q))
                .then(r => {
                    if (!r.ok) throw new Error(r.status)
                    return r.json()
                })
                .then(data => {
                    if (input.value.trim() !== q) return
                    box.textContent = ''
                    if (data.results.length == 0) {
                        box.textContent = 'Ничего не найдено'
                    }
                    data.results.forEach(item => {
                        let a = document.createElement('a')
                        a.href = item.url
                        let title = document.createElement('span')
                        title.textContent = item.title
                        let meta = document.createElement('small')
                        meta.textContent = item.meta
                        a.append(title, meta)
                        box.append(a)
                    })
                })
                .catch(() => {
                    if (input.value.trim() === q) box.textContent = 'Не удалось выполнить поиск'
                })
        }, 250)
    })

    document.addEventListener('click', e => {
        if (!input.form.contains(e.target)) box.hidden = true
    })
})
