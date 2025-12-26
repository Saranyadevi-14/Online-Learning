from django.contrib import admin
from .models import Course, Module, VideoLecture, Enrollment, Progress, Review, Payment

admin.site.register(Course)
admin.site.register(Module)
admin.site.register(VideoLecture)
admin.site.register(Enrollment)
admin.site.register(Progress)
admin.site.register(Review)
admin.site.register(Payment)