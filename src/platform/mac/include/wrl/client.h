// ComPtr for the Mac build: the part of it that ValEngine uses, over the classes of com.h
#pragma once
#include "com.h"
#include <cstddef>
#include <type_traits>
#include <utility>

namespace Microsoft::WRL {
    template <class T> class ComPtr;

    // What & gives: it is empty when it reaches the one who fills it, and it is still possible to ask for the address of the ComPtr
    template <class T> class ComPtrRef {
    public:
        explicit ComPtrRef(ComPtr<T>* p) : p_(p) {}
        operator T**() const { return p_->ReleaseAndGetAddressOf(); }
        operator void**() const { return reinterpret_cast<void**>(p_->ReleaseAndGetAddressOf()); }
        operator ComPtr<T>*() const { return p_; }
        using Type = T;
    private:
        ComPtr<T>* p_;
    };

    template <class T> class ComPtr {
    public:
        ComPtr() = default;
        ComPtr(std::nullptr_t) {}
        ComPtr(T* p) : p_(p) { hold(); }
        ComPtr(const ComPtr& o) : p_(o.p_) { hold(); }
        ComPtr(ComPtr&& o) noexcept : p_(std::exchange(o.p_, nullptr)) {}
        template <class U> requires std::is_convertible_v<U*, T*> ComPtr(const ComPtr<U>& o) : p_(o.Get()) { hold(); }
        ~ComPtr() { Reset(); }
        ComPtr& operator=(ComPtr o) noexcept {
            std::swap(p_, o.p_);
            return *this;
        }

        T* Get() const { return p_; }
        T* operator->() const { return p_; }
        T& operator*() const { return *p_; }
        explicit operator bool() const { return p_ != nullptr; }
        T* const* GetAddressOf() const { return &p_; }
        T** GetAddressOf() { return &p_; }
        T** ReleaseAndGetAddressOf() {
            Reset();
            return &p_;
        }
        ComPtrRef<T> operator&() { return ComPtrRef<T>(this); }
        void Reset() {
            if (T* p = std::exchange(p_, nullptr)) p->Release();
        }
        void Attach(T* p) {
            Reset();
            p_ = p;
        }
        T* Detach() { return std::exchange(p_, nullptr); }
        HRESULT CopyTo(T** to) const {
            hold();
            *to = p_;
            return S_OK;
        }
        template <class U> HRESULT As(ComPtr<U>* to) const {
            *to = ComPtr<U>(dynamic_cast<U*>(p_));
            return *to ? S_OK : E_NOINTERFACE;
        }
        template <class U> HRESULT As(ComPtrRef<U> to) const { return As(static_cast<ComPtr<U>*>(to)); }
        friend bool operator==(const ComPtr& a, const ComPtr& b) { return a.p_ == b.p_; }
        friend bool operator==(const ComPtr& a, std::nullptr_t) { return !a.p_; }
    private:
        void hold() const { if (p_) p_->AddRef(); }
        T* p_ = nullptr;
    };
}
