from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import IntegrityError
from django.db.models import Avg
import razorpay
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponseBadRequest

from .models import (
    Course,
    Module,
    Enrollment,
    Progress,
    VideoLecture,
    Review,
    Payment,
)

# Razorpay client (global)
client = razorpay.Client(
    auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
)


# ----------------- Auth & basic pages ----------------- #

def home(request):
    courses = Course.objects.all()
    return render(request, "courses/home.html", {"courses": courses})


def register(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()

        if not username or not password:
            messages.error(request, "Username and password are required.")
            return render(request, "courses/register.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken. Choose another one.")
            return render(request, "courses/register.html")

        try:
            User.objects.create_user(username=username, password=password)
            messages.success(request, "Account created. Please log in.")
            return redirect("courses:login")
        except IntegrityError:
            messages.error(request, "Something went wrong. Try again.")

    return render(request, "courses/register.html")


def user_login(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()

        user = authenticate(username=username, password=password)
        if user:
            login(request, user)
            return redirect("courses:student_dashboard")
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, "courses/login.html")


def user_logout(request):
    logout(request)
    return redirect("courses:login")


# ----------------- Dashboard (progress + recommendations + payments) ----------------- #

@login_required
def student_dashboard(request):
    # Enrolled courses
    enrollments = (
        Enrollment.objects.filter(student=request.user)
        .select_related("course")
        .order_by("-enrolled_date")
    )

    # Course-wise progress percentage
    items = []
    for e in enrollments:
        total = VideoLecture.objects.filter(module__course=e.course).count()
        done = Progress.objects.filter(
            student=request.user,
            video__module__course=e.course,
            completed=True,
        ).count()
        percent = round((done / total) * 100) if total else 0
        items.append(
            {
                "enrollment": e,
                "percent": percent,
            }
        )

    # Recommended courses (not yet enrolled)
    recommended = Course.objects.exclude(
        enrollment__student=request.user
    )[:3]

    # Recent payments
    payments = Payment.objects.filter(
        student=request.user
    ).order_by("-created_at")[:5]

    return render(
        request,
        "courses/dashboard.html",
        {
            "items": items,
            "recommended": recommended,
            "payments": payments,
        },
    )


# ----------------- Course detail + reviews ----------------- #

@login_required
def course_detail(request, id):
    course = get_object_or_404(Course, id=id)

    # user enrolled?
    is_enrolled = Enrollment.objects.filter(
        student=request.user, course=course
    ).exists()

    # average rating + existing review
    avg_rating = course.reviews.aggregate(avg=Avg("rating"))["avg"]
    user_review = None
    if is_enrolled:
        user_review = Review.objects.filter(
            course=course, student=request.user
        ).first()

    # handle review submit (enrolled students only)
    if request.method == "POST" and is_enrolled:
        rating = int(request.POST.get("rating", 0))
        comment = request.POST.get("comment", "").strip()

        if rating < 1 or rating > 5:
            messages.error(request, "Rating must be between 1 and 5.")
        else:
            Review.objects.update_or_create(
                course=course,
                student=request.user,
                defaults={"rating": rating, "comment": comment},
            )
            messages.success(request, "Your review has been saved.")
            return redirect("courses:course_detail", id=course.id)

    reviews = course.reviews.select_related("student").order_by("-created_at")

    # modules & completed lecture ids (for progress / list)
    modules = Module.objects.filter(course=course).prefetch_related("videolecture_set")
    completed_ids = list(
        Progress.objects.filter(
            student=request.user,
            video__module__course=course,
            completed=True,
        ).values_list("video_id", flat=True)
    )

    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "is_enrolled": is_enrolled,
            "avg_rating": avg_rating,
            "user_review": user_review,
            "reviews": reviews,
            "modules": modules,
            "completed_ids": completed_ids,
        },
    )


@login_required
def enroll_course(request, id):
    course = get_object_or_404(Course, id=id)
    Enrollment.objects.get_or_create(student=request.user, course=course)
    messages.success(request, f"You enrolled in {course.title}.")
    return redirect("courses:student_dashboard")


@login_required
def mark_lecture_complete(request, lecture_id):
    lecture = get_object_or_404(VideoLecture, id=lecture_id)
    Progress.objects.update_or_create(
        student=request.user,
        video=lecture,
        defaults={"completed": True},
    )
    messages.success(request, "Lecture marked as completed.")
    return redirect("courses:course_detail", id=lecture.module.course.id)


# ----------------- Payments (Razorpay) ----------------- #

@login_required
def create_order(request, course_id):
    course = get_object_or_404(Course, id=course_id, is_paid=True)

    # already enrolled na direct course page
    if Enrollment.objects.filter(student=request.user, course=course).exists():
        messages.info(request, "You are already enrolled in this course.")
        return redirect("courses:course_detail", id=course.id)

    amount = int(course.price * 100)  # rupees -> paise

    order = client.order.create(
        dict(amount=amount, currency="INR", payment_capture="0")
    )

    Payment.objects.create(
        student=request.user,
        course=course,
        razorpay_order_id=order["id"],
        amount=amount,
    )

    context = {
        "course": course,
        "order": order,
        "razorpay_key": settings.RAZORPAY_KEY_ID,
        "callback_url": "/payment/handler/",
    }
    return render(request, "courses/checkout.html", context)


@csrf_exempt
def payment_handler(request):
    if request.method != "POST":
        return HttpResponseBadRequest("Invalid method")

    payment_id = request.POST.get("razorpay_payment_id", "")
    order_id = request.POST.get("razorpay_order_id", "")
    signature = request.POST.get("razorpay_signature", "")

    try:
        params = {
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
        }
        client.utility.verify_payment_signature(params)

        payment = Payment.objects.get(razorpay_order_id=order_id)
        client.payment.capture(payment_id, payment.amount)

        payment.razorpay_payment_id = payment_id
        payment.razorpay_signature = signature
        payment.status = "Success"
        payment.save()

        Enrollment.objects.get_or_create(
            student=payment.student,
            course=payment.course,
        )

        messages.success(request, "Payment successful! You are now enrolled.")
        return redirect("courses:student_dashboard")

    except razorpay.errors.SignatureVerificationError:
        Payment.objects.filter(razorpay_order_id=order_id).update(status="Failed")
        return render(request, "courses/payment_failed.html")
    except Exception as e:
        return HttpResponseBadRequest(str(e))
