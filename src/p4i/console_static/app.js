// Assistant Point4 : suivi en direct de l'installation et aide à la saisie.
// Aucun contenu reçu n'est inséré comme HTML : seulement du texte (textContent).
(function () {
  "use strict";

  // Champs « retapez exactement … » : indique quand la saisie correspond.
  document.querySelectorAll("input[data-attendu]").forEach(function (champ) {
    function verifier() {
      champ.classList.toggle("juste", champ.value.trim() === champ.getAttribute("data-attendu"));
    }
    champ.addEventListener("input", verifier);
    verifier();
  });

  var liste = document.getElementById("progression");
  if (!liste || liste.getAttribute("data-actif") !== "1") return;

  function rafraichir() {
    fetch("/api/etat", { credentials: "same-origin", cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
      .then(function (data) {
        data.etapes.forEach(function (x) {
          var li = liste.querySelector('li[data-id="' + CSS.escape(x.id) + '"]');
          if (!li) return;
          li.className = x.classe;
          var etat = li.querySelector(".etat");
          if (etat) etat.textContent = x.libelle;
        });
        if (!data.travail.actif) {
          window.location.reload();
        } else {
          setTimeout(rafraichir, 2000);
        }
      })
      .catch(function () { setTimeout(rafraichir, 5000); });
  }
  setTimeout(rafraichir, 1500);
})();
