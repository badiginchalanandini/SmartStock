import { useState, useEffect } from 'react'
import { X } from 'lucide-react'

// Inferred category labels from dataset — clearly marked as inferred
// These are NOT official names from the original dataset
const INFERRED_CATEGORIES = [
  'Processed Foods', 'Specialty Items', 'Condiments', 'Beverages',
  'Fresh Produce', 'Dairy & Eggs', 'Frozen Foods', 'Bakery',
  'Snacks', 'Organic', 'Meat & Seafood', 'Personal Care',
  'Household', 'Baby Products', 'Health', 'Beverages-Cold',
  'Packaged Goods', 'Deli', 'Canned & Jarred', 'Alcohol',
  'Staples & Grains', 'Ready Meals', 'Confectionery', 'Pet Food',
  'Cleaning', 'Paper & Tissue', 'Vitamins', 'Chilled Ready Meals',
  'Toiletries', 'Stationery', 'Seasonal', 'Misc Grocery',
  // User-defined categories for custom products
  'Other',
]

export default function ProductModal({ mode, product, onClose, onSave }) {
  const isEdit = mode === 'edit'
  const [form, setForm] = useState({
    name: '', category: 'Fresh Produce', store_id: '',
    price: '', current_stock: '', unit: 'units', description: '',
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [stores, setStores] = useState([])

  // Load stores from the API
  useEffect(() => {
    fetch((import.meta.env.VITE_API_URL || 'http://localhost:8000/api') + '/meta')
      .then(r => r.json())
      .then(data => {
        // stores is an array of store_id strings like "store_0", "store_1", etc.
        setStores((data.stores || []).slice(0, 50))  // limit for dropdown usability
      })
      .catch(() => setStores([]))
  }, [])

  useEffect(() => {
    if (isEdit && product) {
      setForm({
        name:          product.name || product.label || '',
        category:      product.category || 'Fresh Produce',
        store_id:      product.store_id || '',
        price:         product.price ?? '',
        current_stock: product.current_stock ?? '',
        unit:          product.unit || 'units',
        description:   product.description || '',
      })
    }
  }, [isEdit, product])

  const field = (k, v) => setForm(f => ({ ...f, [k]: v }))

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    if (!form.name.trim()) { setError('Product name is required'); return }
    setLoading(true)
    try {
      await onSave({
        ...form,
        price:         parseFloat(form.price) || 0,
        current_stock: parseInt(form.current_stock) || 0,
      })
      onClose()
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to save product')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 p-5">
          <h2 className="text-lg font-bold text-slate-800">
            {isEdit ? 'Edit Product' : 'Add New Product'}
          </h2>
          <button onClick={onClose} className="rounded-lg p-1.5 hover:bg-slate-100" aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && (
            <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">{error}</div>
          )}

          <div className="rounded-lg bg-blue-50 border border-blue-200 p-3 text-xs text-blue-700">
            This creates a user-added product. It will be stored separately from the
            865 FreshRetailNet-50K dataset products. ML predictions for new products
            use a cold-start category average.
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="col-span-2">
              <label className="block text-sm font-medium text-slate-700 mb-1">Product Name *</label>
              <input value={form.name} onChange={e => field('name', e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                placeholder="e.g. Organic Almond Milk 1L" required />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Category
                <span className="ml-1 text-xs text-amber-600">[inferred labels]</span>
              </label>
              <select value={form.category} onChange={e => field('category', e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500">
                {INFERRED_CATEGORIES.map(c => <option key={c}>{c}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Store</label>
              <select value={form.store_id} onChange={e => field('store_id', e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500">
                <option value="">-- Select store --</option>
                {stores.map(s => <option key={s} value={s}>{s}</option>)}
                {/* Fallback if stores not loaded */}
                {!stores.length && <option value="store_0">store_0</option>}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Price</label>
              <input type="number" min="0" step="0.01" value={form.price}
                onChange={e => field('price', e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                placeholder="0.00" />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Current Stock</label>
              <input type="number" min="0" value={form.current_stock}
                onChange={e => field('current_stock', e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                placeholder="0" />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Unit</label>
              <input value={form.unit} onChange={e => field('unit', e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                placeholder="units / kg / L" />
            </div>

            <div className="col-span-2">
              <label className="block text-sm font-medium text-slate-700 mb-1">Description</label>
              <textarea value={form.description} onChange={e => field('description', e.target.value)}
                rows={2}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                placeholder="Optional product description" />
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose}
              className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium hover:bg-slate-50">
              Cancel
            </button>
            <button type="submit" disabled={loading}
              className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50">
              {loading ? 'Saving…' : isEdit ? 'Save Changes' : 'Add Product'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
