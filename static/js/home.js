document.addEventListener('DOMContentLoaded', function () {
    const gif = document.querySelector('img[src*="loop.gif"]')
    const statCards = document.querySelectorAll('.bg-white.rounded-3.shadow-sm.border')

    if (gif) {
        gif.addEventListener('mouseenter', function () {
            this.style.transform = 'scale(1.02)'
        })

        gif.addEventListener('mouseleave', function () {
            this.style.transform = 'scale(1)'
        })
    }

    statCards.forEach((card) => {
        card.addEventListener('mouseenter', function () {
            this.style.transform = 'translateY(-3px)'
        })

        card.addEventListener('mouseleave', function () {
            this.style.transform = 'translateY(0)'
        })
    })
})