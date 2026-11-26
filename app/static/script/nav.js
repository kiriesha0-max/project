let nav = document.querySelector('.nav')
let burger = document.querySelector('.burger')
let userMenu = document.querySelector('.user_menu')
let avatarBtn = document.querySelector('.avatar_btn')

if (nav && burger) {
    burger.addEventListener('click', () => {
        nav.classList.toggle('open')
        burger.setAttribute('aria-expanded', nav.classList.contains('open'))
    })
}

if (userMenu && avatarBtn) {
    avatarBtn.addEventListener('click', () => {
        userMenu.classList.toggle('open')
        avatarBtn.setAttribute('aria-expanded', userMenu.classList.contains('open'))
    })

    document.addEventListener('click', e => {
        if (!userMenu.contains(e.target)) {
            userMenu.classList.remove('open')
            avatarBtn.setAttribute('aria-expanded', 'false')
        }
    })
}
