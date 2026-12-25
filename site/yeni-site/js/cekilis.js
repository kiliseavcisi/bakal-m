"use strict";
(() => {
  const kartlar = JSON.parse(document.getElementById("kartlar").textContent);
  const deste = document.getElementById("deste");
  const kapalilar = [...deste.querySelectorAll(".kapali")];
  const yuvalar = [...document.querySelectorAll(".yuva")];
  const yonerge = document.getElementById("yonerge");
  const sonuc = document.getElementById("sonuc");
  const azHareket = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hareket = window.gsap && !azHareket ? window.gsap : null;
  let kalan, cekilen;

  const rastgele = (n) => crypto.getRandomValues(new Uint32Array(1))[0] % n;

  function dagit() {
    kalan = kartlar.slice();
    cekilen = 0;
    sonuc.hidden = true;
    yonerge.textContent = "Sorunu tut. Hazır olduğunda desteden ilk kartını seç.";
    yuvalar.forEach((y) => {
      y.classList.remove("dolu");
      y.querySelector(".yer").replaceChildren();
      y.querySelector(".kad").textContent = "";
      y.querySelector(".ksoru").textContent = "";
      y.querySelector("a")?.remove();
    });
    kapalilar.forEach((b) => { b.disabled = false; b.style.visibility = ""; });
    deste.hidden = false;
    if (hareket) hareket.fromTo(kapalilar, { y: -60, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.5, stagger: 0.07, ease: "back.out(1.4)", clearProps: "transform,opacity,visibility" });
  }

  function cek(dugme) {
    if (dugme.disabled || cekilen >= 3) return;
    dugme.disabled = true;
    dugme.style.visibility = "hidden";
    const kart = kalan.splice(rastgele(kalan.length), 1)[0];
    const yuva = yuvalar[cekilen++];
    const img = new Image(360, 620);
    img.src = kart.img;
    img.alt = kart.ad + " kartı";
    yuva.classList.add("dolu");
    yuva.querySelector(".yer").append(img);
    yuva.querySelector(".kad").textContent = kart.ad;
    yuva.querySelector(".ksoru").textContent = kart.soru;
    const bag = document.createElement("a");
    bag.href = `tarot-egitimi.html#ders-${kart.ders}`;
    bag.textContent = `Ders ${kart.ders} →`;
    yuva.append(bag);
    // açılan kart ekran dışında kaldıysa görünür yap
    const kutu = yuva.getBoundingClientRect();
    if (cekilen === 1 && kutu.top > innerHeight * 0.55) {
      document.getElementById("yonerge").scrollIntoView({ behavior: hareket ? "smooth" : "auto", block: "start", inline: "nearest" });
    }
    if (hareket) {
      hareket.fromTo(img, { rotationY: -180, y: 90, scale: 0.7 }, { rotationY: 0, y: 0, scale: 1, duration: 0.9, ease: "power3.out" });
      hareket.fromTo([yuva.querySelector(".kad"), yuva.querySelector(".ksoru")], { autoAlpha: 0, y: 12 }, { autoAlpha: 1, y: 0, delay: 0.55, duration: 0.4, stagger: 0.12 });
    }
    const sira = ["İlk kart açıldı. Şimdi ikinciyi seç.", "Bir kart kaldı: önündeki.", "Üç kartın açık. Soruları sırayla kendine sor."];
    yonerge.textContent = kart.ad + ". " + sira[cekilen - 1];
    if (cekilen === 3) {
      deste.hidden = true;
      sonuc.hidden = false;
      if (hareket) hareket.from(sonuc, { autoAlpha: 0, y: 24, delay: 0.8, duration: 0.6 });
    }
  }

  kapalilar.forEach((b) => b.addEventListener("click", () => cek(b)));
  document.getElementById("karistir").addEventListener("click", () => { dagit(); kapalilar[0].focus({ preventScroll: true }); scrollTo(0, 0); });
  document.documentElement.classList.add("js");
  dagit();
})();
