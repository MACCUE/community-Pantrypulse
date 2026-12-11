import { BadRequestException, Injectable, NotFoundException } from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';
import { CreateListingDto } from './dto/create-listing.dto';

@Injectable()
export class ListingsService {
  constructor(private readonly prisma: PrismaService) {}

  async create(dto: CreateListingDto) {
    const donor = await this.prisma.user.findUnique({
      where: { id: dto.donorId },
    });

    if (!donor) {
      throw new NotFoundException(`Donor user with id ${dto.donorId} not found`);
    }
    if (donor.role !== 'DONOR' && donor.role !== 'ADMIN') {
      throw new BadRequestException('Only donor or admin users can create listings');
    }

    const expiresAt = new Date(dto.expiresAt);
    const pickupStart = new Date(dto.pickupStart);
    const pickupEnd = new Date(dto.pickupEnd);

    if (pickupEnd <= pickupStart) {
      throw new BadRequestException('Pickup end time must be after pickup start time');
    }
    if (pickupStart <= new Date()) {
      throw new BadRequestException('Pickup start time must be in the future');
    }
    if (expiresAt <= pickupEnd) {
      throw new BadRequestException('Food expiry must be after the pickup window');
    }
    if (expiresAt < new Date()) {
      throw new BadRequestException('Expiry time cannot be in the past');
    }
    if ((dto.remainingQuantity ?? dto.totalQuantity) > dto.totalQuantity) {
      throw new BadRequestException('Remaining quantity cannot exceed total quantity');
    }

    return this.prisma.surplusListing.create({
      data: {
        donorId: dto.donorId,
        title: dto.title,
        description: dto.description ?? null,
        category: dto.category,
        totalQuantity: dto.totalQuantity,
        remainingQuantity: dto.remainingQuantity ?? dto.totalQuantity,
        unit: dto.unit,
        expiresAt: new Date(dto.expiresAt),
        pickupStart: new Date(dto.pickupStart),
        pickupEnd: new Date(dto.pickupEnd),
      },
    });
  }

  async findAll() {
    return this.prisma.surplusListing.findMany({
      orderBy: { createdAt: 'desc' },
    });
  }

  async findOne(id: string) {
    const listing = await this.prisma.surplusListing.findUnique({
      where: { id },
    });

    if (!listing) {
      throw new NotFoundException(`Listing with id ${id} not found`);
    }

    return listing;
  }
}
