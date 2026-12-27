import axios from 'axios'

const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'

export const api = axios.create({ baseURL: BASE })

export const productsApi = {
  list:        (params = {})     => api.get('/products', { params }),
  get:         (pid)             => api.get(`/products/${pid}`),
  create:      (data)            => api.post('/products', data),
  update:      (pid, data)       => api.put(`/products/${pid}`, data),
  remove:      (pid)             => api.delete(`/products/${pid}`),
  updateStock: (pid, quantity)   => api.patch(`/products/${pid}/stock`, null, { params: { quantity } }),
}

export const namesApi = {
  search:      (q, limit = 20)       => api.get('/product-names/search', { params: { q, limit } }),
  all:         ()                    => api.get('/product-names/all'),
  get:         (pid)                 => api.get(`/product-names/${pid}`),
  set:         (pid, data)           => api.post(`/product-names/${pid}`, data),
  bulkImport:  (mappings)            => api.post('/product-names/bulk-import', { mappings }),
  export:      ()                    => api.get('/product-names/export/catalogue'),
}

export const labApi = {
  features:    (pid)   => api.get(`/lab/product-features/${pid}`),
  estimate:    (data)  => api.post('/lab/estimate-demand', data),
  restock:     (data)  => api.post('/lab/restock-calculator', data),
  scenario:    (data)  => api.post('/lab/scenario', data),
}

export const categoriesApi = {
  list: () => api.get('/categories'),
}
