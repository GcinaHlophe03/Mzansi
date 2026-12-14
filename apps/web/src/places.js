export const directoryCities = [
  ['Durban', 'KwaZulu-Natal', -29.8587, 31.0218],
  ['Johannesburg', 'Gauteng', -26.2041, 28.0473],
  ['Cape Town', 'Western Cape', -33.9249, 18.4241],
  ['Pretoria', 'Gauteng', -25.7479, 28.2293],
  ['Gqeberha', 'Eastern Cape', -33.9608, 25.6022],
  ['Bloemfontein', 'Free State', -29.0852, 26.1596],
  ['Polokwane', 'Limpopo', -23.9045, 29.4689],
  ['Mbombela', 'Mpumalanga', -25.4745, 30.9703],
  ['Kimberley', 'Northern Cape', -28.7384, 24.7636],
  ['Rustenburg', 'North West', -25.6676, 27.2421],
  ['East London', 'Eastern Cape', -33.0153, 27.9116],
  ['Pietermaritzburg', 'KwaZulu-Natal', -29.6006, 30.3794],
  ['George', 'Western Cape', -33.9645, 22.4597],
  ['Stellenbosch', 'Western Cape', -33.9321, 18.8602],
  ['Upington', 'Northern Cape', -28.4508, 21.2424],
  ['Mahikeng', 'North West', -25.8652, 25.6442],
]

export function closestCity({ latitude, longitude, accuracy }) {
  if (accuracy > 20000) return null
  const radians = Math.PI / 180
  let nearest = null
  let distance = 30
  for (const [city, province, lat, lng] of directoryCities) {
    const north = (lat - latitude) * 111
    const east = (lng - longitude) * 111 * Math.cos(latitude * radians)
    const candidate = Math.hypot(north, east)
    if (candidate < distance) {
      distance = candidate
      nearest = { city, province }
    }
  }
  return nearest
}
