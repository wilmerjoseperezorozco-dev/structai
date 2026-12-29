// Fotografías de obras civiles usadas en el sitio, con su licencia y autoría (2026-12-11).
// Todas vienen de Wikimedia Commons con licencia CC BY-SA, que exige dar crédito al autor, enlazar la licencia e
// indicar si se modificó la obra. Aquí solo se redujeron a 2400 px y se recomprimieron (JPEG, calidad 80).
// Antes de agregar una foto: licencia libre verificada en su página, sin personas identificables y al menos 2400 px.

export type Obra = {
  archivo: string;
  obra: string;
  lugar: string;
  autor: string;
  licencia: string;
  licenciaUrl: string;
  fuente: string;
  alt: string;
};

export const OBRAS: Record<"pumarejoAereo" | "viaducto" | "pumarejo", Obra> = {
  pumarejoAereo: {
    archivo: "/obras/pumarejo-2020.jpg",
    obra: "Puente Pumarejo",
    lugar: "Barranquilla, Colombia",
    autor: "Jeaz0717",
    licencia: "CC BY-SA 4.0",
    licenciaUrl: "https://creativecommons.org/licenses/by-sa/4.0/",
    fuente: "https://commons.wikimedia.org/wiki/File:PuentePumarejoBAQ2020.jpg",
    alt: "Vista aérea del puente Pumarejo sobre el río Magdalena, con Barranquilla al fondo",
  },
  viaducto: {
    archivo: "/obras/viaducto.jpg",
    obra: "Viaducto César Gaviria Trujillo",
    lugar: "Pereira, Colombia",
    autor: "ledpup",
    licencia: "CC BY-SA 2.0",
    licenciaUrl: "https://creativecommons.org/licenses/by-sa/2.0/",
    fuente: "https://commons.wikimedia.org/wiki/File:El_Viaducto,_Pereira,_Colombia.jpg",
    alt: "Pilonos y tirantes del viaducto atirantado César Gaviria Trujillo sobre el río Otún",
  },
  pumarejo: {
    archivo: "/obras/pumarejo.jpg",
    obra: "Puente Laureano Gómez (Pumarejo antiguo)",
    lugar: "Barranquilla, Colombia",
    autor: "Fvengoechea",
    licencia: "CC BY-SA 3.0",
    licenciaUrl: "https://creativecommons.org/licenses/by-sa/3.0/",
    fuente: "https://commons.wikimedia.org/wiki/File:Puente_Pumarejo.JPG",
    alt: "Pilono y tirantes del puente Laureano Gómez sobre el río Magdalena",
  },
};
