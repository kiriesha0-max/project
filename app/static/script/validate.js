let emailRe = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/
let phoneRe = /^\+?[0-9\s\-()]{10,18}$/

function checkField(field) {
    let value = field.value.trim()

    if (field.type == 'radio') {
        let group = field.form.querySelectorAll('input[name="' + field.name + '"]')
        let checked = Array.from(group).some(r => r.checked)
        return checked ? '' : 'Выберите вариант ответа'
    }
    if (['checkbox', 'file', 'hidden', 'submit'].includes(field.type)) return ''
    if (field.required && value == '') return 'Заполните это поле.'
    if (value == '') return ''
    if (field.type == 'email' && !emailRe.test(value)) return 'Введите корректный адрес почты.'
    if (field.hasAttribute('data-phone') && !phoneRe.test(value)) return 'Введите телефон в формате +7 900 123-45-67'
    if (field.minLength > 0 && value.length < field.minLength) return 'Минимум символов: ' + field.minLength
    if (field.maxLength > 0 && value.length > field.maxLength) return 'Максимум символов: ' + field.maxLength
    return ''
}

function showError(field, text) {
    let holder = field.closest('.field') || field.parentNode
    let old = holder.querySelector('.error_js')
    if (old) old.remove()
    field.removeAttribute('aria-invalid')
    if (text) {
        let p = document.createElement('p')
        p.className = 'error error_js'
        p.textContent = text
        holder.append(p)
        field.setAttribute('aria-invalid', 'true')
    }
}

document.querySelectorAll('form[data-validate]').forEach(form => {
    form.noValidate = true
    let fields = form.querySelectorAll('input, textarea, select')

    fields.forEach(field => {
        field.addEventListener('blur', () => showError(field, checkField(field)))
    })

    form.addEventListener('submit', e => {
        let first = null
        fields.forEach(field => {
            let text = checkField(field)
            showError(field, text)
            if (text && !first) first = field
        })
        if (first) {
            e.preventDefault()
            first.focus()
        }
    })
})
