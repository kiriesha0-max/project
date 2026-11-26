let slides = document.querySelectorAll('.popular_flex .slide')
let left = document.querySelector('.slider_left')
let right = document.querySelector('.slider_right')
let index = 0

function show(n) {
    index = (n + slides.length) % slides.length
    slides.forEach((slide, i) => {
        slide.classList.toggle('open', i === index)
    })
}

if (slides.length > 1 && left && right) {
    left.addEventListener('click', () => show(index - 1))
    right.addEventListener('click', () => show(index + 1))
}
