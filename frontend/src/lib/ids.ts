const ID_PATTERN = /^[1-9]\d*$/
const MAX_ID = 2_147_483_647

/** The positive whole number the text states, or null when the API would not accept it as an ID. */
export function parseId(text: string): number | null {
  const id = Number(text)
  return ID_PATTERN.test(text) && id <= MAX_ID ? id : null
}
