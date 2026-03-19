export const config = {
  matcher: '/:path*',
}

export default function middleware(request) {
  const basicAuth = request.headers.get('authorization')

  if (basicAuth) {
    const authValue = basicAuth.split(' ')[1]
    const [user, pwd] = atob(authValue).split(':')

    if (user === 'CCTOPGUN' && pwd === 'CCTJTG6999') {
      return // ✅ อนุญาตให้เข้าได้
    }
  }

  // ❌ ยังไม่ได้ login → แสดง popup ให้กรอก username/password
  return new Response('Authentication required', {
    status: 401,
    headers: {
      'WWW-Authenticate': 'Basic realm="Revenue Dashboard"',
    },
  })
}
