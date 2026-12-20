import axios from 'axios'

const instance = axios.create({ baseURL: '/', withCredentials: true, timeout: 600000 })

async function request(config) {
  try {
    const resp = await instance.request(config)
    const body = resp.data
    if (body && body.ok) return body.data
    throw new Error((body && body.error) || '请求失败')
  } catch (e) {
    if (e.response?.data?.error) throw new Error(e.response.data.error)
    if (e.message) throw e
    throw new Error('网络错误')
  }
}

const http = {
  get: (url, params) => request({ method: 'get', url, params }),
  post: (url, data) => request({ method: 'post', url, data }),
  put: (url, data) => request({ method: 'put', url, data }),
  del: (url) => request({ method: 'delete', url }),
}

/** 大文件上传（XMLHttpRequest 带进度） */
export function upload(url, form, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', url, true)
    xhr.withCredentials = true
    xhr.timeout = 600000
    if (onProgress) {
      onProgress(0)
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && e.total) onProgress(Math.round((e.loaded / e.total) * 100))
      }
      xhr.upload.onload = () => onProgress(100)
    }
    xhr.onload = () => {
      let body = null
      try { body = JSON.parse(xhr.responseText) } catch { /* ignore */ }
      if (body && body.ok) resolve(body.data)
      else reject(new Error((body && body.error) || `上传失败（${xhr.status}）`))
    }
    xhr.onerror = () => reject(new Error('网络错误，上传失败'))
    xhr.ontimeout = () => reject(new Error('上传超时，请重试'))
    xhr.send(form)
  })
}

export default http
