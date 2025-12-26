from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Course(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    thumbnail = models.ImageField(upload_to="thumbnails/")
    is_paid = models.BooleanField(default=False)
    price = models.DecimalField(
        max_digits=8, decimal_places=2, default=0
    )  # e.g. 1999.00
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    order = models.IntegerField()

    def __str__(self):
        return self.title


class VideoLecture(models.Model):
    module = models.ForeignKey(Module, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    # பழைய FileField இருந்தா remove/comment
    # video = models.FileField(upload_to='videos/')
    video_url = models.URLField(blank=True, null=True)
    duration = models.CharField(max_length=20)

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    enrolled_date = models.DateTimeField(auto_now_add=True)


class Progress(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE)
    video = models.ForeignKey(VideoLecture, on_delete=models.CASCADE)
    completed = models.BooleanField(default=False)

class Review(models.Model):
    course = models.ForeignKey(Course, related_name="reviews",
                               on_delete=models.CASCADE)
    student = models.ForeignKey(User, related_name="course_reviews",
                                on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("course", "student")  # one review per course per student

    def __str__(self):
        return f"{self.course.title} - {self.student.username} ({self.rating})"


class Payment(models.Model):
    STATUS_CHOICES = (
        ("Created", "Created"),
        ("Success", "Success"),
        ("Failed", "Failed"),
    )

    student = models.ForeignKey(User, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    razorpay_order_id = models.CharField(max_length=100, unique=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=255, blank=True, null=True)
    amount = models.IntegerField()  # paise
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="Created"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.course.title} - {self.student.username} ({self.status})"
