package com.apex.health.repository;

import com.apex.health.model.MLModel;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;
import java.util.List;
import java.util.UUID;

@Repository
public interface MLModelRepository extends JpaRepository<MLModel, UUID> {
    List<MLModel> findByIsActiveTrue();
    List<MLModel> findByModelType(MLModel.ModelType type);
}
