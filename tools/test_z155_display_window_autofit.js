const assert=require('assert');
const D=require('../web/display_modules');

// Przypadek użytkownika z Z154: okno 24x12, moduł 28x16 (2 mm/stronę).
// Po zwiększeniu wysokości okna do 20 moduł ma urosnąć do 24, a szerokość zostać 28.
assert.equal(D.growModuleForWindow(20,16,12,4),24);
assert.equal(D.growModuleForWindow(24,28,24,4),28);

// Większy historyczny zapas jest zachowany, nie zastępowany minimalnym 4 mm.
assert.equal(D.growModuleForWindow(55,50,30,4),75);

// Zmniejszenie okna nigdy nie zmniejsza modułu.
assert.equal(D.growModuleForWindow(10,28,24,4),28);

// Minimalny zapas to 4 mm łącznie, gdy wcześniejszy zapas był mniejszy.
assert.equal(D.growModuleForWindow(21,20,19,4),25);

console.log('Z155 display window auto-fit PASS');
